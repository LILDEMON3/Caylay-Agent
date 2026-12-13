"""Tier: BL · Stage 2 · Keep per-call extraction distinct from bounded timeline reading."""

from datetime import datetime

import structlog

from orgmap.dal.interfaces.preparation import PreparationStore
from orgmap.shared import preparation_constants as defaults
from orgmap.shared.errors import ConfigurationError
from orgmap.shared.models.preparation import (
    Metadata,
    PairPage,
    PairRequest,
    PreparationPlan,
    QueueEntry,
    Rendered,
)
from orgmap.shared.models.scope import RunScope


class PreparationService:
    def __init__(self, store: PreparationStore) -> None:
        self.store = store

    def prepare(self, scope: RunScope, payload: dict) -> None:
        plan = PreparationPlan.model_validate(payload)
        if bool(plan.expansion) != bool(plan.round):
            raise ConfigurationError("Expansion requires both a positive round and accounts")
        plan.noise = tuple(sorted({marker.strip().lower() for marker in plan.noise}))
        count = self.store.publish(scope, plan)
        structlog.get_logger().info("preparation.published", outcome="ready" if count else "empty")

    def queue(self, scope: RunScope, offset: int, limit: int) -> list[QueueEntry]:
        return self.store.queue(scope, offset, limit)

    def metadata(self, scope: RunScope, conversation_id: str) -> Metadata | None:
        return self.store.metadata(scope, conversation_id)

    def render(self, scope: RunScope, conversation_id: str) -> Rendered | None:
        return self.store.render(scope, conversation_id)

    def pair(
        self,
        scope: RunScope,
        account_a: str,
        account_b: str,
        offset: int = 0,
        token_cap: int = defaults.PAIR_BUDGET,
        window_start: datetime | None = None,
        window_end: datetime | None = None,
    ) -> PairPage:
        """Bound by UTF-8 bytes, a conservative token budget for byte-fallback tokenizers."""
        request = PairRequest(
            account_a=account_a,
            account_b=account_b,
            offset=offset,
            token_cap=token_cap,
            window_start=window_start,
            window_end=window_end,
        )
        if window_start and window_end and window_end <= window_start:
            raise ConfigurationError("window_end must be after window_start")
        chunk = self.store.pair_slice(scope, request)
        if len(chunk.encode()) <= token_cap:
            return PairPage(text=chunk, next_offset=None)
        # The slice ends on a Unicode boundary. Return whole lines where possible.
        prefix = chunk.encode()[:token_cap].decode(errors="ignore")
        end = prefix.rfind("\n") + 1 or len(prefix)
        return PairPage(text=prefix[:end], next_offset=offset + end)
