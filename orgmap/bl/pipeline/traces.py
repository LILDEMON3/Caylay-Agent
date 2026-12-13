"""Tier: BL · Keep monitoring independent of pipeline and exporter availability."""

from time import monotonic
from uuid import UUID

import structlog

from orgmap.dal.interfaces.traces import TraceReader, TraceUnavailable
from orgmap.shared.logging import log_context
from orgmap.shared.models.scope import RunScope
from orgmap.shared.models.traces import TracePage

__all__ = ["Traces", "TraceUnavailable"]


class Traces:
    def __init__(self, reader: TraceReader | None) -> None:
        self.reader = reader

    def read(self, scope: RunScope, page: int, trace_id: UUID | None = None) -> TracePage | None:
        if self.reader is None:
            raise TraceUnavailable("Opik is disabled for this deployment")
        start = monotonic()
        outcome = "failed"
        with log_context(scope, stage="traces"):
            try:
                result = (
                    self.reader.detail(scope, trace_id, page)
                    if trace_id
                    else self.reader.history(scope, page)
                )
                outcome = "ok" if result else "missing"
                return result
            except Exception as exc:
                raise TraceUnavailable("Opik is unavailable") from exc
            finally:
                structlog.get_logger().info(
                    "traces.read", outcome=outcome, duration_ms=(monotonic() - start) * 1000
                )
