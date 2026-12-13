"""Tier: DAL · Stage 2 · Separate queue publication from bounded reading."""

from typing import Protocol

from orgmap.shared.models.preparation import (
    Metadata,
    PairRequest,
    PreparationPlan,
    QueueEntry,
    Rendered,
)
from orgmap.shared.models.scope import RunScope


class PreparationStore(Protocol):
    def publish(self, scope: RunScope, plan: PreparationPlan) -> int: ...

    def queue(self, scope: RunScope, offset: int, limit: int) -> list[QueueEntry]: ...

    def metadata(self, scope: RunScope, conversation_id: str) -> Metadata | None: ...

    def render(self, scope: RunScope, conversation_id: str) -> Rendered | None: ...

    def pair_slice(self, scope: RunScope, request: PairRequest) -> str:
        """Return at most cap + 1 Unicode characters so callers can detect another page."""
        ...
