"""Tier: DAL · Serialize publication per run so concurrent edits never disappear."""

import json
from uuid import UUID

from orgmap.dal.repositories.postgres.connections import PostgresConnections, statement
from orgmap.shared.models.results import MentionPage, Snapshot
from orgmap.shared.models.scope import RunScope
from orgmap.shared.sql.constants import POSTGRES


class PostgresResults:
    def __init__(self, db: PostgresConnections) -> None:
        self.db = db

    def organization_name(self, scope: RunScope) -> str:
        with self.db.registry() as conn:
            result = conn.execute(
                statement(POSTGRES / "results" / "organization_name.sql"),
                {"organization_id": scope.organization_id},
            )
            return str(result.scalar_one())

    def mentions(
        self, scope: RunScope, snapshot_id: UUID | None, term: str, offset: int, limit: int
    ) -> MentionPage | None:
        with self.db.organization(scope) as conn:
            row = (
                conn.execute(
                    statement(POSTGRES / "results" / "mentions.sql"),
                    {
                        "run_id": scope.run_id,
                        "snapshot_id": snapshot_id,
                        "term": term,
                        "page_limit": limit,
                        "page_offset": offset,
                    },
                )
                .mappings()
                .one_or_none()
            )
            return MentionPage.model_validate(row) if row else None

    def load(self, scope: RunScope, snapshot_id: UUID | None = None) -> Snapshot | None:
        with self.db.organization(scope) as conn:
            params = {"run_id": scope.run_id, "snapshot_id": snapshot_id}
            row = (
                conn.execute(statement(POSTGRES / "results" / "get_snapshot.sql"), params)
                .mappings()
                .one_or_none()
            )
            return Snapshot.model_validate(row) if row else None

    def publish(self, scope: RunScope, expected: UUID | None, snapshot: Snapshot) -> bool:
        values = {
            k: json.dumps(v, allow_nan=False) for k, v in snapshot.model_dump(mode="json").items()
        }
        params = {
            **values,
            "run_id": scope.run_id,
            "expected": expected,
            "snapshot_id": snapshot.tree.snapshot_id,
        }
        with self.db.organization(scope) as conn:
            conn.execute(statement(POSTGRES / "runs" / "lock_run.sql"), params).one()
            return (
                conn.scalar(statement(POSTGRES / "results" / "publish_snapshot.sql"), params)
                is not None
            )
