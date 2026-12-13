"""Tier: Cross-cutting · Let services trace operations without importing an exporter."""

from contextlib import AbstractContextManager, nullcontext
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field, HttpUrl

from orgmap.shared.constants import TraceDefaults


class Tracer(Protocol):
    """Keep trace ownership and error reporting inside the configured provider."""

    def model_usage(self, model: str, prompt: int, completion: int, cost: float | None) -> None: ...

    def span(self, name: str) -> AbstractContextManager[str | None]:
        """Yield the enclosing trace ID so records can link to the full operation."""
        ...


class DisabledTracer:
    """Preserve the same control flow when operators explicitly turn tracing off."""

    def model_usage(self, model: str, prompt: int, completion: int, cost: float | None) -> None:
        pass

    def span(self, name: str) -> AbstractContextManager[None]:
        return nullcontext()


class TraceSettings(BaseModel):
    """Require explicit exporter selection before loading any SDK."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    provider: str = TraceDefaults.DISABLED
    url: HttpUrl | None = None
    project: str = Field(default=TraceDefaults.PROJECT, min_length=1)
