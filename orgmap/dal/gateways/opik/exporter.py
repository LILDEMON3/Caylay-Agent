"""Tier: DAL · Export scoped metadata through Opik without capturing arguments."""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import TYPE_CHECKING, Protocol

import structlog

from orgmap.dal.gateways.opik.reader import OpikReader
from orgmap.shared.constants import LOG_CONTEXT_KEY, TraceDefaults
from orgmap.shared.errors import ConfigurationError
from orgmap.shared.registry import Registry
from orgmap.shared.tracing import DisabledTracer, Tracer, TraceSettings

if TYPE_CHECKING:
    from opik.api_objects.span.span_client import Span
    from opik.api_objects.trace.trace_client import Trace


class Exporter(Tracer, Protocol):
    def __init__(self, settings: TraceSettings) -> None: ...


exporters = Registry[Exporter]()
log = structlog.get_logger()


@exporters.register(TraceDefaults.DISABLED)
class NoExport(DisabledTracer):
    def __init__(self, settings: TraceSettings) -> None:
        super().__init__()


@exporters.register(TraceDefaults.OPIK)
class OpikExporter:
    """Use nested SDK spans with the enclosing trace ID on all linked records."""

    def __init__(self, settings: TraceSettings) -> None:
        url = settings.url
        if not url or url.username or url.password or url.query or url.fragment:
            raise ConfigurationError("Set an explicit Opik API URL without credentials")
        os.environ.setdefault(TraceDefaults.ANALYTICS_ENV, "false")
        from opik import Opik

        self._client = Opik(project_name=settings.project, host=str(url), batching=False)
        self.reader = OpikReader(self._client.rest_client, settings.project)
        self._current: ContextVar[tuple[Trace | Span, str] | None] = ContextVar(
            "opik_operation", default=None
        )

    def model_usage(self, model: str, prompt: int, completion: int, cost: float | None) -> None:
        """Attach counts to the current child span without sending prompt contents."""
        from opik.api_objects.span.span_client import Span

        active = self._current.get()
        if active is None or not isinstance(active[0], Span):
            return
        usage = dict(
            prompt_tokens=prompt, completion_tokens=completion, total_tokens=prompt + completion
        )
        try:
            active[0].update(model=model, usage=usage, total_cost=cost)
        except Exception as exc:
            log.warning("trace.usage_failed", error_type=type(exc).__name__)

    @contextmanager
    def span(self, name: str) -> Iterator[str | None]:
        """Exporter outages must not retry paid model calls or hide handler errors."""
        parent = self._current.get()
        context = structlog.contextvars.get_contextvars().get(LOG_CONTEXT_KEY, {})
        fields = {key: value for key, value in context.items() if value is not None}
        try:
            operation: Trace | Span
            if parent is None:
                operation = self._client.trace(name=name, metadata=fields)
                trace_id = operation.id
            else:
                operation = parent[0].span(
                    name=name,
                    metadata=fields,
                    type="llm" if name.startswith("llm.") or name.endswith(".model") else "general",
                )
                trace_id = parent[1]
        except Exception as exc:
            log.warning("trace.start_failed", error_type=type(exc).__name__)
            # Suppress accounting on the parent when a child could not start.
            token = self._current.set(None)
            try:
                yield parent[1] if parent else None
            finally:
                self._current.reset(token)
            return

        token = self._current.set((operation, trace_id))
        outcome = "failed"
        try:
            yield trace_id
            outcome = "succeeded"
        finally:
            self._current.reset(token)
            try:
                operation.end(output={"outcome": outcome})
            except Exception as exc:
                log.warning("trace.end_failed", error_type=type(exc).__name__)
