"""Tier: BL · Resolve sources and policies before starting a resumable sync."""

from collections.abc import Callable

from pydantic import ValidationError

from orgmap.bl.ingestion.sync import FetchPolicy, collect, transcribe
from orgmap.dal.interfaces.ingestion import (
    CommunicationReader,
    RunIngestion,
    SourceError,
    TranscriptNormaliser,
    TranscriptReader,
)
from orgmap.shared.constants import QueueDefaults
from orgmap.shared.errors import ConfigurationError, InvalidSubmission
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
from orgmap.shared.models.jobs import RunSubmission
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

    def validate_submission(self, request: RunSubmission) -> None:
        """Check the same adapter registry the worker uses without opening private resources."""
        if not request.sources:
            raise InvalidSubmission(
                "Provide sources to start a run, or use the ID route with defer=true"
            )
        kinds = {s.kind for s in request.sources}
        ids = {s.source_id for s in request.sources}
        if len(kinds) != len(request.sources) or len(ids) != len(request.sources):
            raise InvalidSubmission("Provide unique source IDs and one binding per kind")
        try:
            plan = SyncPlan.model_validate(dict(request.params, seeds=request.seeds))
            if plan.round:
                raise InvalidSubmission("Only research can request expansion rounds")
            fetch = self.policies.resolve(plan.fetch_policy)().enabled()
            if "communication" not in kinds or (fetch and "transcript" not in kinds):
                raise InvalidSubmission(
                    "A communication source and, for full ingestion, a transcript source are required"
                )
            for source in request.sources:
                self._validate_source(source)
        except ConfigurationError as exc:
            raise InvalidSubmission(str(exc)) from exc
        except ValidationError as exc:
            raise InvalidSubmission("Invalid ingestion parameters") from exc

    def _validate_source(self, source: Source) -> None:
        self._readers[source.kind](source.adapter)
        self.normalisers.resolve(source.normaliser)

    def add_source(self, scope: RunScope, source: Source) -> Source:
        self._validate_source(source)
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
        # The run-local source insert accepts exact replays after a crash.
        for binding in payload.get(QueueDefaults.SOURCES_KEY, []):
            self.add_source(scope, Source.model_validate(binding))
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
