"""Tier: Presentation · Bind reviewer identity to the upstream reviewer identity."""

from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID

from fastapi import APIRouter, HTTPException

from orgmap.bl.feedback.service import Feedback, ReviewError, VersionService
from orgmap.presentation.api.scope import ClientDep, OrganizationDep, RunDep
from orgmap.shared.models.extraction import Catalog, CatalogOption
from orgmap.shared.models.feedback import (
    Agreement,
    Approval,
    Draft,
    LibraryItem,
    Rating,
    Review,
    Score,
    Version,
    VersionKind,
)


@contextmanager
def checked() -> Iterator[None]:
    try:
        yield
    except ReviewError as exc:
        raise HTTPException(409, str(exc)) from exc


def review_router(feedback: Feedback) -> APIRouter:
    api = APIRouter(prefix="/{organization_id}", tags=["Feedback"])

    @api.get("/rubric")
    def rubric(scope: OrganizationDep) -> dict[str, dict[str, str]]:
        return feedback.rubric()

    @api.get("/agreement")
    def agreement(scope: OrganizationDep) -> Agreement:
        return feedback.agreement(scope)

    @api.get("/runs/{run_id}/ratings")
    def ratings(scope: RunDep) -> list[Rating]:
        return feedback.ratings(scope)

    @api.post("/runs/{run_id}/ratings", status_code=201)
    def record(scope: RunDep, vote: Review, client: ClientDep) -> Rating:
        with checked():
            return feedback.record(scope, vote, client)

    @api.get("/runs/{run_id}/score")
    def score(scope: RunDep, reference: UUID | None = None) -> Score:
        with checked():
            return feedback.score(scope, reference)

    return api


def version_router(versions: VersionService) -> APIRouter:
    api = APIRouter(prefix="/{organization_id}", tags=["Versions"])

    @api.get("/versions")
    def history(scope: OrganizationDep) -> list[Version]:
        return versions.store.history(scope)

    @api.post("/versions", status_code=201)
    def draft(scope: OrganizationDep, body: Draft) -> Version:
        with checked():
            return versions.draft(scope, body)

    @api.get("/library")
    def library(scope: OrganizationDep) -> list[LibraryItem]:
        return versions.store.library()

    @api.post("/library/{base_id}/import", status_code=201)
    def import_base(scope: OrganizationDep, base_id: UUID) -> Version:
        with checked():
            return versions.import_base(scope, base_id)

    @api.post("/versions/{kind}/{version_id}/promote")
    def promote(
        scope: OrganizationDep,
        kind: VersionKind,
        version_id: UUID,
        body: Approval,
        client: ClientDep,
    ) -> Version:
        with checked():
            return versions.change(scope, kind, version_id, body, False, client)

    @api.post("/versions/{kind}/{version_id}/rollback")
    def rollback(
        scope: OrganizationDep,
        kind: VersionKind,
        version_id: UUID,
        body: Approval,
        client: ClientDep,
    ) -> Version:
        with checked():
            return versions.change(scope, kind, version_id, body, True, client)

    @api.post("/catalogs", status_code=201)
    def catalog(scope: OrganizationDep, body: Catalog) -> Version:
        with checked():
            return versions.draft(
                scope,
                Draft(
                    kind="catalog",
                    name="organization",
                    body=body.model_dump_json(indent=2),
                    purpose="Organization vocabulary",
                ),
            )

    @api.get("/catalogs/{kind}")
    def options(scope: OrganizationDep, kind: str) -> dict[UUID, list[CatalogOption]]:
        if kind not in Catalog.model_fields:
            raise HTTPException(404, "Unknown catalog kind")
        return {
            v.version_id: getattr(Catalog.model_validate_json(v.body), kind)
            for v in history(scope)
            if v.kind == "catalog"
        }

    return api
