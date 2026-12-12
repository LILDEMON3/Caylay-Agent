"""Tier: DAL · Keep database locks and retry persistence behind a queue contract."""

from datetime import timedelta
from typing import Protocol
from uuid import UUID

from pydantic import BaseModel

from orgmap.shared.models.scope import OrganizationScope, RunScope


class QueueStore[Job: BaseModel, Lease: BaseModel](Protocol):
    """Workers discover runs within one authorized organization and environment."""

    def enqueue(self, scope: RunScope, job: Job) -> UUID: ...

    def get(self, scope: RunScope, job_id: UUID) -> Job | None: ...

    def claim(self, scope: OrganizationScope, worker_id: str, ttl: timedelta) -> Lease | None:
        """Atomically acquire one due job, returning its run scope and ownership token."""
        ...

    def renew(self, lease: Lease, ttl: timedelta) -> bool: ...

    def complete(self, lease: Lease) -> bool:
        """All lease mutations return False when ownership expired or changed."""
        ...

    def fail(self, lease: Lease, error_code: str, retry_after: timedelta | None) -> bool:
        """A missing delay records terminal failure, leaving policy to the caller."""
        ...
