"""Tier: DAL · Use independent schema-bound transactions for copies and switches."""

import json
from uuid import UUID

from sqlalchemy import Connection

from orgmap.dal.repositories.postgres.connections import PostgresConnections, statement
from orgmap.shared.models.feedback import LibraryItem, Rating, Version
from orgmap.shared.models.scope import OrganizationScope, RunScope
from orgmap.shared.sql.constants import POSTGRES


def _insert(conn: Connection, v: Version) -> None:
    params = v.model_dump()
    params["metrics"] = json.dumps(v.metrics, allow_nan=False)
    conn.execute(statement(POSTGRES / "feedback" / "save_version.sql"), params)


class PostgresVersions:
    def __init__(self, db: PostgresConnections) -> None:
        self.db = db

    def library(self) -> list[LibraryItem]:
        with self.db.registry() as conn:
            rows = conn.execute(statement(POSTGRES / "feedback" / "list_base.sql")).mappings()
            return [LibraryItem.model_validate(row) for row in rows]

    def save(self, scope: OrganizationScope, version: Version) -> None:
        with self.db.organization(scope) as conn:
            _insert(conn, version)

    def pinned(self, scope: RunScope, key: str) -> Version | None:
        with self.db.organization(scope) as conn:
            params = {"run_id": scope.run_id, "key": key}
            row = (
                conn.execute(statement(POSTGRES / "feedback" / "pinned_version.sql"), params)
                .mappings()
                .one_or_none()
            )
            return Version.model_validate(row) if row else None

    def pin(self, scope: RunScope, version: Version) -> Version:
        params = {
            "run_id": scope.run_id,
            "key": f"{version.kind}/{version.name}",
            "id": str(version.version_id),
        }
        with self.db.organization(scope) as conn:
            _insert(conn, version)
            conn.execute(statement(POSTGRES / "feedback" / "pin_version.sql"), params)
            row = (
                conn.execute(statement(POSTGRES / "feedback" / "pinned_version.sql"), params)
                .mappings()
                .one()
            )
            return Version.model_validate(row)

    def tested(self, scope: OrganizationScope, version: Version) -> bool:
        with self.db.organization(scope) as conn:
            params = {"key": f"{version.kind}/{version.name}", "id": str(version.version_id)}
            return bool(
                conn.scalar(statement(POSTGRES / "feedback" / "tested_version.sql"), params)
            )

    def activate(
        self,
        scope: OrganizationScope,
        version: Version,
        expected: UUID | None,
        action: str,
        actor: str,
    ) -> bool:
        params = {
            "kind": version.kind,
            "name": version.name,
            "key": f"{version.kind}/{version.name}",
            "version_id": version.version_id,
            "status": scope.env,
            "prior_id": expected,
            "action": action,
            "actor": actor,
        }
        with self.db.organization(scope) as conn:
            conn.execute(statement(POSTGRES / "feedback" / "lock_version.sql"), params)
            if (
                conn.scalar(statement(POSTGRES / "feedback" / "current_version.sql"), params)
                != expected
            ):
                return False
            _insert(conn, version)
            conn.execute(statement(POSTGRES / "feedback" / "retire_version.sql"), params)
            conn.execute(statement(POSTGRES / "feedback" / "activate_version.sql"), params)
            conn.execute(statement(POSTGRES / "feedback" / "version_event.sql"), params)
        return True

    def history(self, scope: OrganizationScope) -> list[Version]:
        with self.db.organization(scope) as conn:
            rows = conn.execute(statement(POSTGRES / "feedback" / "list_versions.sql")).mappings()
            return [Version.model_validate(row) for row in rows]


class PostgresReviews:
    def __init__(self, db: PostgresConnections) -> None:
        self.db = db

    def record(self, scope: RunScope, review: Rating) -> Rating:
        with self.db.organization(scope) as conn:
            params = review.model_dump(mode="json")
            params["run_id"] = scope.run_id
            params["facts"] = json.dumps(params["facts"], allow_nan=False)
            row = (
                conn.execute(statement(POSTGRES / "feedback" / "save_rating.sql"), params)
                .mappings()
                .one()
            )
            return Rating.model_validate(row)

    def ratings(self, scope: RunScope) -> list[Rating]:
        with self.db.organization(scope) as conn:
            rows = conn.execute(
                statement(POSTGRES / "feedback" / "list_ratings.sql"), {"run_id": scope.run_id}
            ).mappings()
            return [Rating.model_validate(row) for row in rows]

    def paired(self, scope: OrganizationScope) -> list[list[str]]:
        with self.db.organization(scope) as conn:
            return list(conn.scalars(statement(POSTGRES / "feedback" / "paired_ratings.sql")))
