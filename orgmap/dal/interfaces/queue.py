"""Tier: DAL · Keep database locks and retry persistence behind a queue contract."""

from contextlib import AbstractContextManager
from datetime import timedelta
from typing import Protocol
from uuid import UUID

from pydantic import BaseModel

from orgmap.shared.models.jobs import (
    JobLease,
    JobRequest,
    JobStatus,
    NewRun,
    OrganizationLabel,
    RunStatus,
    RunSummary,
)
from orgmap.shared.models.scope import OrganizationScope, RunScope
from orgmap.shared.types import Environment


class QueueStore[Job: BaseModel, Lease: BaseModel](Protocol):
    """Workers discover runs within one authorized organization and environment."""

    def enqueue(self, scope: RunScope, job: Job) -> UUID: ...

    def get(self, scope: RunScope, job_id: UUID) -> Job | None: ...

    def claim(self, scope: OrganizationScope, worker_id: str, ttl: timedelta) -> Lease | None:
        """Atomically acquire one due job, returning its run scope and ownership token."""
        ...

    def pause(self, lease: Lease) -> bool: ...

    def renew(self, lease: Lease, ttl: timedelta) -> bool: ...

    def complete(self, lease: Lease) -> bool:
        """All lease mutations return False when ownership expired or changed."""
        ...

    def fail(self, lease: Lease, error_code: str, retry_after: timedelta | None) -> bool:
        """A missing delay records terminal failure, leaving policy to the caller."""
        ...


class RunStore(Protocol):
    """Run creation and its initial job must commit or roll back together."""

    def organizations(self, name: str | None) -> list[OrganizationLabel]: ...

    def history(
        self,
        scope: OrganizationScope,
        cursor: UUID | None,
        status: str | None,
        prefix: str,
        limit: int,
    ) -> list[RunSummary]: ...

    def create(self, scope: RunScope, run: NewRun, job: JobRequest | None) -> UUID | None: ...

    def exists(self, scope: RunScope) -> bool: ...

    def read(self, scope: RunScope) -> RunStatus: ...

    def find_job(self, scope: OrganizationScope, job_id: UUID) -> JobStatus | None: ...

    def health(self) -> bool: ...

    def check_route(self, scope: OrganizationScope) -> None: ...


class WorkerQueue(QueueStore[JobRequest, JobLease], Protocol):
    """Keep worker discovery, fencing and durable progress behind the queue port."""

    def active(self, env: Environment) -> list[OrganizationScope]: ...

    def executing(self, lease: JobLease) -> AbstractContextManager[None]: ...

    def record_trace(self, lease: JobLease, trace_id: str) -> None: ...

    def progress(self, lease: JobLease, stage: str, status: str) -> None: ...

    def completed_stages(self, lease: JobLease) -> set[str]: ...
