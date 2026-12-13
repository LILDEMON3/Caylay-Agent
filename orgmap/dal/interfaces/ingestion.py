"""Tier: DAL · Couple cursor progress to durable page writes, independent of storage engine."""

from collections.abc import Iterable, Iterator
from typing import Protocol

from orgmap.shared.models.ingestion import (
    Account,
    Batch,
    Checkpoint,
    Conversation,
    IngestionSettings,
    Page,
    Progress,
    Segment,
    Source,
    SyncPlan,
    Transcript,
)
from orgmap.shared.models.scope import RunScope


class SourceError(Exception):
    """A source could not fulfill its contract. Never attach payloads or credentials."""


class CommunicationReader(Protocol):
    def __init__(self, scope: RunScope, source: Source, settings: IngestionSettings) -> None: ...

    def pages(self, accounts: list[str], cursor: str | None, plan: SyncPlan) -> Iterator[Page]: ...


class TranscriptReader(Protocol):
    def __init__(self, scope: RunScope, source: Source, settings: IngestionSettings) -> None: ...

    def read(self, requested: Iterable[str], cursor: str | None) -> Iterator[Transcript]: ...


class TranscriptNormaliser(Protocol):
    def normalise(self, conversation: Conversation, raw: Transcript) -> list[Segment]: ...


class SourceStore(Protocol):
    def add_source(self, source: Source) -> None: ...

    def sources(self) -> list[Source]: ...

    def status(self, offset: int, limit: int) -> Progress: ...

    def batches(self, offset: int, limit: int) -> list[Batch]: ...

    def accounts(self, offset: int, limit: int) -> list[Account]: ...

    def session(self, conversation_id: str) -> Conversation | None: ...

    def messages(self, msg_id: str, radius: int) -> list[Segment]: ...


class SyncStore(Protocol):
    def begin(
        self, source: Source, batch_id: str, accounts: list[str], plan: SyncPlan
    ) -> Checkpoint: ...

    def save_page(self, state: Checkpoint, page: Page) -> list[str]: ...

    def aggregate(self, max_endpoint_users: int) -> None: ...

    def fail(self, state: Checkpoint, code: str) -> None: ...

    def stage_transcripts(self, source: Source, key: str, plan: SyncPlan) -> Checkpoint: ...

    def pending(self, key: str, limit: int) -> list[str]: ...

    def target(self, key: str, conversation_id: str) -> Conversation | None: ...

    def save_transcript(
        self, state: Checkpoint, raw: Transcript, segments: list[Segment]
    ) -> None: ...

    def finish(self, state: Checkpoint) -> None: ...


class RunIngestion(SourceStore, SyncStore, Protocol):
    """Bind both ports to the same transaction provider for a run."""
