"""Tier: DAL · Atomically charge retries before providers receive any request."""

from uuid import UUID

from orgmap.dal.repositories.postgres.connections import PostgresConnections, statement
from orgmap.dal.repositories.postgres.constants import SQL_DIR
from orgmap.shared.models.optimization import Optimization
from orgmap.shared.models.scope import OrganizationScope, RunScope


class PostgresOptimization:
    def __init__(self, db: PostgresConnections) -> None:
        self.db = db

    def create(self, scope: RunScope, record: Optimization) -> None:
        params = {
            "opt_id": record.opt_id,
            "run_id": scope.run_id,
            "max_calls": record.request.max_calls,
            "seconds": record.request.seconds,
            "record": record.model_dump_json(),
        }
        with self.db.organization(scope) as conn:
            conn.execute(statement(SQL_DIR / "create_optimization.sql"), params)

    def get(self, scope: OrganizationScope, opt_id: UUID) -> Optimization | None:
        with self.db.organization(scope) as conn:
            row = conn.execute(
                statement(SQL_DIR / "get_optimization.sql"), {"opt_id": opt_id}
            ).one_or_none()
            if row is None:
                return None
            return Optimization.model_validate(dict(row.record, calls=row.calls))

    def save(self, scope: RunScope, record: Optimization) -> None:
        with self.db.organization(scope) as conn:
            params = {
                "opt_id": record.opt_id,
                "run_id": scope.run_id,
                "record": record.model_dump_json(),
            }
            conn.execute(statement(SQL_DIR / "save_optimization.sql"), params).one()

    def reserve(self, scope: RunScope, opt_id: UUID) -> bool:
        with self.db.organization(scope) as conn:
            params = {"opt_id": opt_id, "run_id": scope.run_id}
            return conn.scalar(statement(SQL_DIR / "reserve_call.sql"), params) is not None
