"""Tier: DAL · Publish one response and its restart point in the same transaction."""

import json
from collections.abc import Iterator
from contextlib import contextmanager
from hashlib import sha256

from duckdb import DuckDBPyConnection
from pydantic import BaseModel, TypeAdapter

from orgmap.dal.interfaces.ingestion import SourceError
from orgmap.dal.interfaces.workspace import Workspace
from orgmap.dal.repositories.duckdb.ingestion.constants import sql
from orgmap.shared.models.ingestion import (
    Account,
    Batch,
    Checkpoint,
    Communication,
    Conversation,
    Page,
    Progress,
    Segment,
    Source,
    SyncPlan,
    Transcript,
)
from orgmap.shared.models.scope import RunScope


def rows[T: BaseModel](db: DuckDBPyConnection, model: type[T]) -> list[T]:
    names = [column[0] for column in db.description]
    return [model.model_validate(dict(zip(names, row, strict=True))) for row in db.fetchall()]


class IngestionStore:
    def __init__(self, workspace: Workspace, scope: RunScope) -> None:
        self.workspace = workspace
        self.scope = scope

    @contextmanager
    def _open(self) -> Iterator[DuckDBPyConnection]:
        with self.workspace.connect(self.scope) as db:
            db.execute(sql("schema"))
            yield db

    def add_source(self, source: Source) -> None:
        with self._open() as db:
            db.execute(sql("register"), [source.source_id, source.kind, source.model_dump_json()])
            if source not in self._sources(db):
                raise SourceError("A source ID or kind is already bound in this run")

    def _sources(self, db: DuckDBPyConnection) -> list[Source]:
        return [Source.model_validate_json(row[0]) for row in db.execute(sql("sources")).fetchall()]

    def sources(self) -> list[Source]:
        with self._open() as db:
            return self._sources(db)

    def status(self, offset: int, limit: int) -> Progress:
        with self._open() as db:
            db.execute(sql("counts"))
            counts = dict(zip((item[0] for item in db.description), db.fetchall()[0], strict=True))
            return Progress(
                counts=counts,
                checkpoints=rows(db.execute(sql("progress"), [limit, offset]), Checkpoint),
            )

    def accounts(self, offset: int, limit: int) -> list[Account]:
        with self._open() as db:
            return rows(db.execute(sql("accounts"), [limit, offset]), Account)

    def batches(self, offset: int, limit: int) -> list[Batch]:
        with self._open() as db:
            return rows(db.execute(sql("batches"), [limit, offset]), Batch)

    def session(self, conversation_id: str) -> Conversation | None:
        with self._open() as db:
            result = rows(db.execute(sql("session"), [conversation_id]), Conversation)
            return result[0] if result else None

    def messages(self, msg_id: str, radius: int) -> list[Segment]:
        with self._open() as db:
            args = {"msg_id": msg_id, "radius": radius}
            return rows(db.execute(sql("messages"), args), Segment)

    def begin(
        self, source: Source, batch_id: str, accounts: list[str], plan: SyncPlan
    ) -> Checkpoint:
        # Include the window and account list. Never reuse a watermark for another query.
        query = json.dumps([accounts, plan.window_start, plan.window_end], default=str)
        with self._open() as db:
            db.execute(sql("batch"), [batch_id, plan.round, accounts])
            return self._checkpoint(db, source, batch_id, sha256(query.encode()).hexdigest())

    def _checkpoint(
        self, db: DuckDBPyConnection, source: Source, key: str, query: str | None = None
    ) -> Checkpoint:
        db.execute(sql("checkpoint"), {"source": source.source_id, "scope": key, "query": query})
        return rows(db.execute(sql("state"), [source.source_id, key]), Checkpoint)[0]

    def _advance(
        self,
        db: DuckDBPyConnection,
        state: Checkpoint,
        after: str | None,
        done: bool,
        watermark: str | None = None,
    ) -> None:
        advanced = db.execute(
            sql("advance"),
            {
                "after": after,
                "before": state.cursor,
                "done": done,
                "watermark": watermark,
                "scope": state.scope,
                "source": state.source_id,
            },
        ).fetchone()
        if advanced is None:
            raise SourceError("Stale sync cursor")

    def _record(self, db: DuckDBPyConnection, state: Checkpoint, body: str, key: str) -> None:
        meta = {"scope": state.scope, "cursor": state.cursor, "key": key}
        db.execute(sql("payload"), [state.source_id, json.dumps(meta), body])

    def save_page(self, state: Checkpoint, page: Page) -> list[str]:
        done = page.next_cursor is None
        with self.workspace.connect(self.scope) as db:
            if page.next_cursor is not None:
                seen = db.execute(sql("seen"), [state.scope, page.next_cursor]).fetchone()
                if seen is None:
                    raise SourceError("Communication source repeated a previous cursor")
            self._record(db, state, page.body, state.scope)
            serialized = TypeAdapter(list[Communication]).dump_json(page.rows).decode()
            db.execute(sql("stage_page"), {"rows": serialized})
            db.execute(sql("conversations"))
            if db.execute(sql("inconsistent")).fetchall()[0][0]:
                raise SourceError("Conflicting participants, endpoints or times for conversation")
            db.execute(sql("observations"), {"batch": state.scope})
            conflicts = db.execute(sql("conflicts")).fetchall()
            db.execute(sql("mark_conflicts"))
            db.execute(sql("partial"))
            if done:
                db.execute(sql("full"), {"batch": state.scope})
            db.execute(
                sql("batch_progress"), [len(page.rows), "done" if done else "running", state.scope]
            )
            self._advance(db, state, page.next_cursor, done, page.watermark)
            return [row[0] for row in conflicts]

    def fail(self, state: Checkpoint, code: str) -> None:
        with self.workspace.connect(self.scope) as db:
            db.execute(sql("fail"), [code, state.source_id, state.scope])
            db.execute(sql("fail_batch"), [state.scope])

    def aggregate(self, max_endpoint_users: int) -> None:
        with self.workspace.connect(self.scope) as db:
            db.execute(sql("usage"))
            db.execute(sql("endpoints"), {"max_users": max_endpoint_users})

    def stage_transcripts(self, source: Source, key: str, plan: SyncPlan) -> Checkpoint:
        with self._open() as db:
            state = self._checkpoint(db, source, key)
            if not state.done:
                db.execute(
                    sql("schedule"),
                    {"key": key, "start_at": plan.window_start, "end_at": plan.window_end},
                )
            return state

    def pending(self, key: str, limit: int) -> list[str]:
        with self.workspace.connect(self.scope) as db:
            return [r[0] for r in db.execute(sql("pending"), [key, limit]).fetchall()]

    def target(self, key: str, conversation_id: str) -> Conversation | None:
        with self.workspace.connect(self.scope) as db:
            result = rows(db.execute(sql("target"), [key, conversation_id]), Conversation)
            return result[0] if result else None

    def save_transcript(self, state: Checkpoint, raw: Transcript, segments: list[Segment]) -> None:
        with self.workspace.connect(self.scope) as db:
            cid = raw.conversation_id
            if not db.execute(sql("claim"), [state.scope, cid]).fetchone():
                raise SourceError("Transcript job was already claimed")
            self._record(db, state, raw.body, cid)
            db.execute(sql("clear"), [cid])
            serialized = TypeAdapter(list[Segment]).dump_json(segments).decode()
            db.execute(sql("segments"), {"rows": serialized})
            db.execute(sql("received"), [cid])
            self._advance(db, state, raw.next_cursor, False)

    def finish(self, state: Checkpoint) -> None:
        with self.workspace.connect(self.scope) as db:
            if db.execute(sql("pending"), [state.scope, 1]).fetchone():
                raise SourceError("Transcripts missing from source")
            self._advance(db, state, None, True)
