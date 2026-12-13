"""Tier: BL · Keep content immutable across draft, activation, promotion and rollback."""

from difflib import unified_diff
from typing import cast
from uuid import NAMESPACE_URL, UUID, uuid5

import structlog
from pydantic import Field, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

from orgmap.bl.extraction.service import output_model
from orgmap.bl.feedback import constants as c
from orgmap.dal.interfaces.feedback import Versions
from orgmap.shared.errors import ConfigurationError
from orgmap.shared.models.extraction import Catalog
from orgmap.shared.models.feedback import Approval, Draft, LibraryItem, Version, VersionKind
from orgmap.shared.models.scope import OrganizationScope, RunScope


class ReviewSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ORGMAP_REVIEW_", frozen=True)
    enable_promotion: bool = False
    min_agreement: float = Field(default=c.MIN_AGREEMENT, ge=0, le=1)
    min_paired_nodes: int = Field(default=c.MIN_PAIRED_NODES, ge=1)
    calibration_target: float = Field(default=c.CALIBRATION_TARGET, ge=0, le=1)
    skill_bytes: int = Field(default=c.SKILL_BYTES, gt=0)


class ReviewError(Exception):
    """A rejected transition or rating can safely be explained to the reviewer."""


def difference(before: str, after: str) -> str:
    return "\n".join(
        unified_diff(
            before.splitlines(),
            after.splitlines(),
            fromfile="parent",
            tofile="proposal",
            lineterm="",
        )
    )


class VersionService:
    def __init__(self, store: Versions, settings: ReviewSettings) -> None:
        self.store = store
        self.settings = settings

    def active(self, scope: OrganizationScope) -> dict[str, str]:
        return {
            f"{v.kind}/{v.name}": str(v.version_id)
            for v in self.store.history(scope)
            if v.active and v.status == scope.env
        }

    def current(self, scope: OrganizationScope, kind: str, name: str) -> Version | None:
        return next(
            (
                v
                for v in self.store.history(scope)
                if v.active and v.kind == kind and v.name == name and v.status == scope.env
            ),
            None,
        )

    def pinned(self, scope: RunScope, kind: str, name: str) -> str | None:
        v = self.store.pinned(scope, f"{kind}/{name}")
        if v and (v.kind != kind or v.name != name or v.status not in {scope.env, "retired"}):
            raise ReviewError("Invalid run pin")
        return v.body if v else None

    def pin_default(self, scope: RunScope, kind: str, name: str, body: str) -> str:
        """An already-started run keeps its original default during a concurrent promotion."""
        version_id = uuid5(NAMESPACE_URL, f"{scope.organization_id}/{kind}/{name}/{body}")
        v = Version(
            version_id=version_id,
            kind=cast(VersionKind, kind),
            name=name,
            body=body,
            purpose=f"Built-in {name} {kind}",
            created_by="builtin",
            status=scope.env,
            diff=difference("", body),
        )
        if self.current(scope, kind, name) is None:
            self.store.activate(scope, v, None, "bootstrap", "system")
        pinned = self.store.pin(scope, v)
        if pinned.body != body:
            raise ReviewError("Concurrent default changed, reload the pinned version")
        return str(pinned.version_id)

    def draft(self, scope: OrganizationScope, draft: Draft) -> Version:
        if scope.env != "test":
            raise ReviewError("Create drafts in test")
        if draft.kind == "skill" and len(draft.body.encode()) > self.settings.skill_bytes:
            raise ReviewError("Skill exceeds configured size")
        if draft.kind == "catalog":
            if draft.name != "organization":
                raise ReviewError("Only one organization catalog is supported")
            try:
                output_model(Catalog.model_validate_json(draft.body))
            except (ValidationError, ConfigurationError) as exc:
                raise ReviewError("Check all catalog kinds, unique IDs and other options") from exc
        old = self.current(scope, draft.kind, draft.name)
        item = Version(
            kind=draft.kind,
            name=draft.name,
            purpose=draft.purpose,
            body=draft.body,
            parent_id=old.version_id if old else None,
            diff=difference(old.body if old else "", draft.body),
            base_id=draft.base_id if isinstance(draft, LibraryItem) else None,
            created_by="library" if isinstance(draft, LibraryItem) else "human",
        )
        self.store.save(scope, item)
        return item

    def import_base(self, scope: OrganizationScope, base_id: UUID) -> Version:
        item = next((v for v in self.store.library() if v.base_id == base_id), None)
        if item is None:
            raise ReviewError("Unknown base version")
        return self.draft(scope, item)

    def change(
        self,
        scope: OrganizationScope,
        kind: str,
        version_id: UUID,
        approval: Approval,
        rollback: bool,
        actor: str,
    ) -> Version:
        source = scope
        if scope.env == "prod":
            if not self.settings.enable_promotion:
                raise ReviewError("Production promotion and rollback are disabled")
            if not rollback:
                source = scope.model_copy(update={"env": "test"})
        version = next(
            (
                v
                for v in self.store.history(source)
                if v.kind == kind and v.version_id == version_id
            ),
            None,
        )
        if version is None:
            raise ReviewError("Unknown version")
        if approval.expected_name is not None and version.name != approval.expected_name:
            raise ReviewError("The selected version belongs to a different name")
        if rollback:
            if version.status != "retired":
                raise ReviewError("Rollback requires a previously active version")
        elif scope.env == "prod":
            self._gate(source, version, approval)
        elif version.active or version.status == "retired":
            raise ReviewError("Use a draft or an inactive test candidate")
        action = "rollback" if rollback else "promote"
        if not self.store.activate(scope, version, approval.expected_active, action, actor):
            raise ReviewError("The active version changed, inspect it before continuing")
        structlog.get_logger().info("version.changed", outcome=action)
        return version.model_copy(update={"status": scope.env, "active": True})

    def _gate(self, test: OrganizationScope, v: Version, approval: Approval) -> None:
        if v.status != "test" or not v.active:
            raise ReviewError("Activate this version in test first")
        if v.created_by == "gepa":
            if v.metrics.get("eligible") is not True or v.metrics.get("baseline") != str(
                approval.expected_active
            ):
                raise ReviewError("Candidate failed the held-out gate or production changed")
        elif not self.store.tested(test, v):
            raise ReviewError("Publish a complete test run using this version first")
