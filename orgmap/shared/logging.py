"""Tier: Cross-cutting · Attach task-local identifiers to structured application events."""

from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID

import structlog
from structlog.types import EventDict, Processor, WrappedLogger

from orgmap.shared import constants
from orgmap.shared.models.scope import OrganizationScope
from orgmap.shared.types import LogLevel


@contextmanager
def log_context(
    scope: OrganizationScope | None = None,
    *,
    stage: str | None = None,
    job_id: UUID | None = None,
    agent_id: str | None = None,
    person_id: str | None = None,
    conversation_id: str | None = None,
    trace_id: str | None = None,
) -> Iterator[None]:
    """Replace the whole context for one operation and restore it even on failure."""
    fields = {}
    if scope is not None:
        fields = scope.model_dump(mode="json", include=set(constants.LOG_SCOPE_FIELDS))
    fields.update(
        stage=stage,
        job_id=str(job_id) if job_id is not None else None,
        agent_id=agent_id,
        person_id=person_id,
        conversation_id=conversation_id,
        trace_id=trace_id,
    )
    with structlog.contextvars.bound_contextvars(**{constants.LOG_CONTEXT_KEY: fields}):
        yield


def _select_fields(allow_transcripts: bool) -> Processor:
    """Drop arbitrary payloads and exception details before JSON serialization."""

    def select(_logger: WrappedLogger, method: str, event: EventDict) -> EventDict:
        safe = {
            key: value
            for key, value in event.items()
            if key in constants.EVENT_FIELDS and isinstance(value, str | int | float | bool)
        }
        context = structlog.contextvars.get_contextvars().get(constants.LOG_CONTEXT_KEY, {})
        safe.update({key: value for key, value in context.items() if value is not None})
        if (
            allow_transcripts
            and method == constants.DEBUG_METHOD
            and isinstance(event.get(constants.TRANSCRIPT_FIELD), str)
        ):
            safe[constants.TRANSCRIPT_FIELD] = event[constants.TRANSCRIPT_FIELD]
        return safe

    return select


def configure_logging(
    level: LogLevel, *, allow_transcripts: bool = constants.DEFAULT_LOG_TRANSCRIPTS
) -> None:
    """Configure stdout once at process startup so container logs are one JSON line per event."""
    structlog.configure(
        wrapper_class=structlog.make_filtering_bound_logger(level),
        logger_factory=structlog.PrintLoggerFactory(),
        processors=[
            _select_fields(allow_transcripts),
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt=constants.LOG_TIMESTAMP_FORMAT, utc=True),
            structlog.processors.JSONRenderer(),
        ],
    )
