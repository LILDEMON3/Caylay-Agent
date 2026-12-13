"""Tier: DAL · Resolve source spans and fence the optimization budget in durable storage."""

from typing import Protocol
from uuid import UUID

from orgmap.shared.models.optimization import Optimization
from orgmap.shared.models.scope import OrganizationScope, RunScope
from orgmap.shared.models.verification import SourceSegment


class OptimizationStore(Protocol):
    def create(self, scope: RunScope, record: Optimization) -> None: ...
    def get(self, scope: OrganizationScope, opt_id: UUID) -> Optimization | None: ...
    def save(self, scope: RunScope, record: Optimization) -> None: ...
    def reserve(self, scope: RunScope, opt_id: UUID) -> bool: ...


class Examples(Protocol):
    def identify(self, scope: RunScope, msg_id: str) -> tuple[str, str, str] | None: ...
    def segments(self, scope: RunScope, conversation_id: str) -> list[SourceSegment]: ...
