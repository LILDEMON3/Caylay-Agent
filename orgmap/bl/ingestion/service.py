"""Tier: BL · Resolve sources and policies before starting a resumable sync."""

from collections.abc import Callable

from orgmap.bl.ingestion.sync import FetchPolicy, collect, transcribe
from orgmap.dal.interfaces.ingestion import (
    CommunicationReader,
    RunIngestion,
    SourceError,
    TranscriptNormaliser,
    TranscriptReader,
)
from orgmap.shared.models.ingestion import (
    Account,
    Batch,
    Conversation,
    IngestionSettings,
    Progress,
    Segment,
    Source,
    SyncPlan,
)
from orgmap.shared.models.scope import RunScope
from orgmap.shared.registry import Registry


class IngestionService:
    def __init__(
        self,
        store: Callable[[RunScope], RunIngestion],
        settings: IngestionSettings,
        communications: Registry[CommunicationReader],
        transcripts: Registry[TranscriptReader],
        normalisers: Registry[TranscriptNormaliser],
        policies: Registry[FetchPolicy],
    ) -> None:
        self.store = store
        self.settings = settings
        self.communications = communications
        self.transcripts = transcripts
        self.normalisers = normalisers
        self.policies = policies
        self._readers = {"communication": communications.resolve, "transcript": transcripts.resolve}

    def add_source(self, scope: RunScope, source: Source) -> Source:
        self._readers[source.kind](source.adapter)
        self.normalisers.resolve(source.normaliser)
        self.store(scope).add_source(source)
        return source

    def sources(self, scope: RunScope) -> list[Source]:
        return self.store(scope).sources()

    def status(self, scope: RunScope, offset: int, limit: int) -> Progress:
        return self.store(scope).status(offset, limit)

    def batches(self, scope: RunScope, offset: int, limit: int) -> list[Batch]:
        return self.store(scope).batches(offset, limit)

    def accounts(self, scope: RunScope, offset: int, limit: int) -> list[Account]:
        return self.store(scope).accounts(offset, limit)

    def session(self, scope: RunScope, conversation_id: str) -> Conversation | None:
        return self.store(scope).session(conversation_id)

    def messages(self, scope: RunScope, msg_id: str, radius: int) -> list[Segment]:
        return self.store(scope).messages(msg_id, radius)

    def sync(self, scope: RunScope, payload: dict) -> None:
        plan = SyncPlan.model_validate(payload)
        store = self.store(scope)
        sources = {source.kind: source for source in store.sources()}
        fetch = self.policies.resolve(plan.fetch_policy)().enabled()
        if "communication" not in sources or (fetch and "transcript" not in sources):
            raise SourceError("Run is missing required source bindings")
        source = sources["communication"]
        reader = self.communications.resolve(source.adapter)(scope, source, self.settings)
        collect(scope, plan, store, source, reader)
        if fetch:
            transcript = sources["transcript"]
            transcribe(
                scope,
                plan,
                store,
                transcript,
                self.transcripts.resolve(transcript.adapter)(scope, transcript, self.settings),
                self.normalisers.resolve(transcript.normaliser)(),
                self.settings.page_size,
            )
