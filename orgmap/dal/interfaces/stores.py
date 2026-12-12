"""Tier: DAL · Keep storage calls scoped and let each domain supply its validated row model."""

from collections.abc import Iterable, Iterator
from typing import Protocol
from uuid import UUID

from pydantic import BaseModel

from orgmap.shared.models.scope import OrganizationScope, RunScope


class RawPayloadStore[Payload: BaseModel](Protocol):
    def save(self, scope: RunScope, payload: Payload) -> UUID: ...

    def fetch(self, scope: RunScope, payload_id: UUID) -> Payload | None: ...


class ConversationStore[Conversation: BaseModel](Protocol):
    def upsert_batch(self, scope: RunScope, conversations: Iterable[Conversation]) -> None:
        """Deduplicate by conversation ID within this run, even after retries."""
        ...

    def chronological(self, scope: RunScope) -> Iterator[Conversation]: ...


class SegmentStore[Segment: BaseModel](Protocol):
    def replace_segments(
        self, scope: RunScope, conversation_id: str, segments: Iterable[Segment]
    ) -> None: ...

    def get_segment(self, scope: RunScope, msg_id: str) -> Segment | None: ...


class EdgeStore[Edge: BaseModel](Protocol):
    def replace_layer(
        self, scope: RunScope, layer: str, params_hash: str, edges: Iterable[Edge]
    ) -> None:
        """Publish a whole layer atomically so readers never see a partial rebuild."""
        ...

    def iter_edges(self, scope: RunScope, layer: str, params_hash: str) -> Iterator[Edge]: ...


class AnalyticsReader(Protocol):
    def count_edges(self, scope: RunScope, layer: str, params_hash: str) -> int: ...


class ClaimStore[Claim: BaseModel](Protocol):
    def save_batch(self, scope: RunScope, claims: Iterable[Claim]) -> None: ...

    def for_subject(self, scope: RunScope, subject_id: str) -> Iterator[Claim]: ...


class BoardStore[Finding: BaseModel](Protocol):
    def publish(self, scope: RunScope, finding: Finding) -> None: ...

    def findings(self, scope: RunScope, person_id: str) -> Iterator[Finding]: ...


class VersionStore[Version: BaseModel](Protocol):
    def save_version(self, scope: OrganizationScope, version: Version) -> None: ...

    def get_version(self, scope: OrganizationScope, kind: str, version_id: str) -> Version | None:
        """Resolve an exact version so a rerun survives later promotions."""
        ...


class RatingStore[Rating: BaseModel](Protocol):
    def record(self, scope: RunScope, rating: Rating) -> None: ...

    def ratings(self, scope: RunScope) -> Iterator[Rating]: ...


class AuditStore[Entry: BaseModel](Protocol):
    def append(self, scope: RunScope, entry: Entry) -> None: ...
