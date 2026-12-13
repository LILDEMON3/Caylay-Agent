"""Tier: DAL · Use one short PostgreSQL transaction per ownership transition."""

from contextlib import AbstractContextManager
from datetime import timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from orgmap.dal.repositories.postgres import constants as sql
from orgmap.dal.repositories.postgres.connections import PostgresConnections, statement
from orgmap.dal.repositories.postgres.runs import enqueue, set_status
from orgmap.shared.errors import LeaseLostError
from orgmap.shared.models.jobs import JobLease, JobRequest
from orgmap.shared.models.scope import OrganizationScope, RunScope
from orgmap.shared.types import Environment


def _params(lease: JobLease) -> dict[str, Any]:
    return {"job_id": lease.job_id, "run_id": lease.scope.run_id, "token": lease.lease_token}


class PostgresQueue:
    """A fresh random token links the single run owner to the corresponding job."""

    def __init__(self, db: PostgresConnections) -> None:
        self._db = db

    def active(self, env: Environment) -> list[OrganizationScope]:
        with self._db.registry() as conn:
            return [
                OrganizationScope(organization_id=org, env=env)
                for org in conn.scalars(statement(sql.ACTIVE_ORGS))
            ]

    def enqueue(self, scope: RunScope, job: JobRequest) -> UUID:
        with self._db.organization(scope) as conn:
            return enqueue(conn, scope.run_id, job)

    def get(self, scope: RunScope, job_id: UUID) -> JobRequest | None:
        with self._db.organization(scope) as conn:
            values = {"run_id": scope.run_id, "job_id": job_id}
            row = conn.execute(statement(sql.JOB_REQUEST), values).mappings().one_or_none()
            return JobRequest.model_validate(row) if row else None

    def claim(self, scope: OrganizationScope, worker_id: str, ttl: timedelta) -> JobLease | None:
        values = {"worker_id": worker_id, "token": uuid4(), "ttl": ttl}
        with self._db.organization(scope) as conn:
            expired = conn.scalar(statement(sql.JOB_EXHAUSTED))
            if expired is not None:
                set_status(conn, expired, "failed")
            row = conn.execute(statement(sql.JOB_CLAIM), values).mappings().one_or_none()
            if row is None:
                return None
            set_status(conn, row["run_id"], "running")
            run = RunScope(**scope.model_dump(), run_id=row["run_id"])
            return JobLease.model_validate({**row, "scope": run})

    def executing(self, lease: JobLease) -> AbstractContextManager[None]:
        return self._db.executing(lease)

    def _transition(
        self, lease: JobLease, path: Path, values: dict[str, Any], run_status: str | None = None
    ) -> bool:
        """Roll back both updates if either ownership check fails."""
        try:
            with self._db.organization(lease.scope) as conn:
                if conn.scalar(statement(path), _params(lease) | values) is None:
                    raise LeaseLostError
                if run_status is not None:
                    set_status(conn, lease.scope.run_id, run_status)
        except LeaseLostError:
            return False
        return True

    def renew(self, lease: JobLease, ttl: timedelta) -> bool:
        return self._transition(lease, sql.JOB_RENEW, {"ttl": ttl})

    def pause(self, lease: JobLease) -> bool:
        """End the current dispatch and release both leases without using a retry."""
        values = {"status": "cancelled", "error_code": "ApprovalRequired", "delay": None}
        return self._transition(lease, sql.JOB_FINISH, values, "paused")

    def complete(self, lease: JobLease) -> bool:
        values = {"status": "succeeded", "error_code": None, "delay": None}
        return self._transition(lease, sql.JOB_FINISH, values, "completed")

    def fail(self, lease: JobLease, error_code: str, retry_after: timedelta | None) -> bool:
        values = {
            "status": "failed" if retry_after is None else "retry_wait",
            "error_code": error_code,
            "delay": retry_after,
        }
        return self._transition(
            lease, sql.JOB_FINISH, values, "failed" if retry_after is None else "queued"
        )

    def record_trace(self, lease: JobLease, trace_id: str) -> None:
        with self.executing(lease), self._db.organization(lease.scope) as conn:
            conn.execute(statement(sql.JOB_TRACE), dict(_params(lease), trace_id=trace_id))

    def progress(self, lease: JobLease, stage: str, status: str) -> None:
        values = dict(_params(lease), stage=stage, attempt=lease.attempts, status=status)
        with self.executing(lease), self._db.organization(lease.scope) as conn:
            conn.execute(statement(sql.JOB_PROGRESS), values)

    def completed_stages(self, lease: JobLease) -> set[str]:
        with self.executing(lease), self._db.organization(lease.scope) as conn:
            return set(conn.scalars(statement(sql.JOB_COMPLETED_STAGES), _params(lease)))
