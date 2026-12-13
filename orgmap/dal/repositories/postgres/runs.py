"""Tier: DAL · Commit run metadata and its first work item as one unit."""

import json
from uuid import UUID

from sqlalchemy import Connection

from orgmap.dal.repositories.postgres import constants as sql
from orgmap.dal.repositories.postgres.connections import PostgresConnections, statement
from orgmap.shared.constants import OrganizationStatus, WorkspaceDefaults
from orgmap.shared.errors import JobConflictError, RunNotFoundError
from orgmap.shared.models.jobs import (
    JobRequest,
    JobStatus,
    NewRun,
    OrganizationLabel,
    RunStatus,
    RunSummary,
)
from orgmap.shared.models.scope import OrganizationScope, RunScope


def set_status(connection: Connection, run_id: UUID, status: str) -> None:
    """Notify after the job and run statuses have both changed in this transaction."""
    connection.execute(statement(sql.RUN_STATUS), {"run_id": run_id, "status": status})
    connection.execute(statement(sql.JOB_EVENT))


def enqueue(connection: Connection, run_id: UUID, job: JobRequest) -> UUID:
    """A key replay returns the existing job even when that job has finished."""
    row = connection.execute(statement(sql.LOCK_RUN), {"run_id": run_id}).one_or_none()
    if row is None:
        raise RunNotFoundError
    params = job.model_dump()
    params.update(run_id=run_id, payload=json.dumps(row.params | job.payload, allow_nan=False))
    existing = connection.execute(statement(sql.JOB_BY_KEY), params).one_or_none()
    if existing:
        if not existing.same_request:
            raise JobConflictError("Work key reused with a different payload")
        return existing.job_id
    decision = job.payload.get("research_decision")
    resume = (
        job.kind == "research"
        and decision in ("approve", "reject")
        and isinstance(job.payload.get("research_thread"), str)
        and bool(job.payload["research_thread"].strip())
    )
    if decision is not None and (row.status != "paused" or not resume):
        raise JobConflictError("A decision requires paused research and a review thread")
    if row.status == "cancelled" or (row.status == "paused" and not resume):
        raise JobConflictError("Run is paused or cancelled")
    job_id = connection.scalar(statement(sql.ENQUEUE), params)
    if job_id is None:
        raise JobConflictError("This run already has active work")
    set_status(connection, run_id, "queued")
    return job_id


class PostgresRuns:
    def __init__(
        self,
        db: PostgresConnections,
        *,
        normal_ttl: int = WorkspaceDefaults.TTL_SECONDS,
        recovery_ttl: int = WorkspaceDefaults.RECOVERY_SECONDS,
    ) -> None:
        self._normal_ttl = normal_ttl
        self._recovery_ttl = recovery_ttl
        self._db = db

    def check_route(self, scope: OrganizationScope) -> None:
        with self._db.organization(scope):
            pass

    def label(self, scope: OrganizationScope) -> OrganizationLabel:
        params = {
            "organization_id": scope.organization_id,
            "status": OrganizationStatus.ACTIVE.value,
        }
        with self._db.registry() as conn:
            row = conn.execute(statement(sql.ACTIVE_ROUTE), params).mappings().one()
            return OrganizationLabel.model_validate(row)

    def history(
        self,
        scope: OrganizationScope,
        cursor: UUID | None,
        status: str | None,
        prefix: str,
        limit: int,
    ) -> list[RunSummary]:
        params = dict(cursor=cursor, status=status, prefix=prefix, row_limit=limit)
        with self._db.organization(scope) as conn:
            rows = conn.execute(statement(sql.RUN_HISTORY), params).mappings()
            return [RunSummary.model_validate(row) for row in rows]

    def health(self) -> bool:
        with self._db.registry() as conn:
            return conn.scalar(statement(sql.REGISTRY_HEALTH)) == 0

    def create(self, scope: RunScope, run: NewRun, job: JobRequest | None) -> UUID | None:
        values = {
            "run_id": scope.run_id,
            "versions": json.dumps(run.versions, allow_nan=False),
            "params": json.dumps(dict(run.params, seeds=run.seeds), allow_nan=False),
        }
        with self._db.organization(scope) as conn:
            if conn.scalar(statement(sql.CREATE_RUN), values) is None:
                raise JobConflictError("Run already exists")
            conn.execute(
                statement(sql.PLAN_RETENTION),
                {
                    "run_id": scope.run_id,
                    "normal": self._normal_ttl,
                    "recovery": self._recovery_ttl,
                },
            )
            return enqueue(conn, scope.run_id, job) if job else None

    def exists(self, scope: RunScope) -> bool:
        with self._db.organization(scope) as conn:
            return bool(conn.scalar(statement(sql.RUN_EXISTS), {"run_id": scope.run_id}))

    def read(self, scope: RunScope) -> RunStatus:
        values = {"run_id": scope.run_id}
        with self._db.organization(scope) as conn:
            row = conn.execute(statement(sql.READ_RUN), values).mappings().one_or_none()
            if row is None:
                raise RunNotFoundError
            jobs = conn.execute(statement(sql.RUN_JOBS), values).mappings().all()
            stages = conn.execute(statement(sql.RUN_PROGRESS), values).mappings().all()
            return RunStatus.model_validate({**row, "jobs": jobs, "stages": stages})

    def find_job(self, scope: OrganizationScope, job_id: UUID) -> JobStatus | None:
        with self._db.organization(scope) as conn:
            row = (
                conn.execute(statement(sql.JOB_STATUS), {"job_id": job_id}).mappings().one_or_none()
            )
            return JobStatus.model_validate(row) if row else None
