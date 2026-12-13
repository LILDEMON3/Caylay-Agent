"""Tier: DAL · Separate trace retrieval from instrumentation."""

from typing import Protocol
from uuid import UUID

from orgmap.shared.models.scope import RunScope
from orgmap.shared.models.traces import TracePage


class TraceUnavailable(Exception):
    """No configured reader, or the configured service did not respond."""


class TraceReader(Protocol):
    def history(self, scope: RunScope, page: int) -> TracePage: ...
    def detail(self, scope: RunScope, trace_id: UUID, page: int) -> TracePage | None: ...
