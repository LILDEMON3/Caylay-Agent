"""Tier: BL · Only completed account queries establish full observation."""

import json
from collections.abc import Iterator
from hashlib import sha256
from itertools import batched
from typing import Protocol

import structlog

from orgmap.dal.interfaces.ingestion import (
    CommunicationReader,
    SourceError,
    SyncStore,
    TranscriptNormaliser,
    TranscriptReader,
)
from orgmap.shared.logging import log_context
from orgmap.shared.models.ingestion import Source, SyncPlan
from orgmap.shared.models.scope import RunScope

log = structlog.get_logger()


class FetchPolicy(Protocol):
    def enabled(self) -> bool: ...


class FullyObserved:
    def enabled(self) -> bool:
        return True


class MetadataOnly:
    def enabled(self) -> bool:
        return False


def key_for(plan: SyncPlan, resource: str, accounts: tuple[str, ...] = ()) -> str:
    value = [plan.model_dump(mode="json"), resource, accounts]
    return sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def collect(
    scope: RunScope, plan: SyncPlan, store: SyncStore, source: Source, reader: CommunicationReader
) -> None:
    accounts = sorted(set(plan.expansion or plan.seeds))
    for batch in batched(accounts, plan.batch_size):
        key = key_for(plan, source.source_id, batch)
        state = store.begin(source, key, list(batch), plan)
        if state.done:
            continue
        try:
            for page in reader.pages(list(batch), state.cursor, plan):
                if page.next_cursor is not None and page.next_cursor == state.cursor:
                    raise SourceError("Pagination cursor did not advance")
                if any(row.account_a not in batch for row in page.rows):
                    raise SourceError("Communication response contains unrequested side A")
                page.rows = [
                    row
                    for row in page.rows
                    if (plan.window_start is None or row.started_at >= plan.window_start)
                    and (plan.window_end is None or row.started_at < plan.window_end)
                ]
                for conversation_id in store.save_page(state, page):
                    with log_context(scope, stage="ingest", conversation_id=conversation_id):
                        log.warning("conversation.direction_conflict")
                if page.next_cursor is None:
                    break
                state.cursor = page.next_cursor
            else:
                raise SourceError("Communication source stopped before its final page")
        except Exception as exc:
            store.fail(state, type(exc).__name__)
            raise
        log.info("source.batch", outcome="complete")
    store.aggregate(plan.max_endpoint_users)


def _requested(store: SyncStore, key: str, page_size: int) -> Iterator[str]:
    while pending := store.pending(key, page_size):
        yield from pending


def transcribe(
    scope: RunScope,
    plan: SyncPlan,
    store: SyncStore,
    source: Source,
    reader: TranscriptReader,
    normaliser: TranscriptNormaliser,
    page_size: int,
) -> None:
    key = key_for(plan, source.source_id)
    state = store.stage_transcripts(source, key, plan)
    if state.done:
        return
    try:
        requested = _requested(store, key, page_size)
        for raw in reader.read(requested, state.cursor):
            conversation = store.target(key, raw.conversation_id)
            if conversation is None:
                continue
            with log_context(scope, stage="ingest", conversation_id=raw.conversation_id):
                segments = normaliser.normalise(conversation, raw)
                store.save_transcript(state, raw, segments)
                state.cursor = raw.next_cursor
                log.debug("transcript.normalised", outcome="complete")
        store.finish(state)
    except Exception as exc:
        store.fail(state, type(exc).__name__)
        raise
