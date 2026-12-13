"""Tier: DAL · A successful conversation writes all claims, acts and its checkpoint together."""

import json
from uuid import uuid5

from orgmap.dal.interfaces.workspace import Workspace
from orgmap.dal.repositories.duckdb.extraction.statements import sql
from orgmap.shared.models.extraction import Batch, Conversation, Extraction
from orgmap.shared.models.scope import RunScope


def _conversation(row: tuple) -> Conversation:
    return Conversation(
        conversation_id=row[0],
        pair_id=row[1],
        position=row[2],
        batch_date=row[3],
        rendered=row[4],
        tags=json.loads(row[5]),
        account_a=row[6],
        account_b=row[7],
        source=row[8],
    )


def _claims(scope: RunScope, batch: Batch) -> list[tuple]:
    conversation = batch.conversation
    rows = []
    for section in Extraction.model_fields:
        if section == "dialogue_acts":
            continue
        for index, claim in enumerate(getattr(batch.output, section)):
            identity = [conversation.conversation_id, batch.prompt_version, section, index]
            hints = claim.model_dump(
                include={"unit_hint", "function_hint", "level_hint", "addressee"}
            )
            rows.append(
                (
                    str(uuid5(scope.run_id, json.dumps(identity))),
                    str(scope.run_id),
                    batch.prompt_version,
                    conversation.source,
                    conversation.pair_id,
                    conversation.conversation_id,
                    section,
                    claim.type,
                    claim.subject,
                    claim.object,
                    claim.value,
                    claim.strength,
                    json.dumps([item.model_dump() for item in claim.evidence]),
                    claim.note,
                    json.dumps(hints),
                    claim.proposal,
                )
            )
    return rows


class ConversationStore:
    def __init__(self, workspace: Workspace) -> None:
        self.workspace = workspace

    def begin(self, scope: RunScope, prompt_version: str, schema: str) -> None:
        with self.workspace.connect(scope) as db:
            db.execute(sql("schema"))
            db.execute(sql("config"), [prompt_version, schema])
            db.execute(sql("plan"), [prompt_version])
            db.execute(sql("invalidate"))

    def page(self, scope: RunScope, prompt_version: str, limit: int) -> list[Conversation]:
        with self.workspace.connect(scope) as db:
            return [_conversation(row) for row in db.execute(sql("page"), [limit]).fetchall()]

    def get(self, scope: RunScope, conversation_id: str) -> Conversation:
        with self.workspace.connect(scope) as db:
            row = db.execute(sql("get"), [conversation_id]).fetchone()
            if not row:
                raise LookupError("Unknown extraction queue item")
            return _conversation(row)

    def save(self, scope: RunScope, batch: Batch) -> None:
        key = batch.conversation.conversation_id
        claims = _claims(scope, batch)
        acts = [
            (
                act.msg_id,
                str(scope.run_id),
                key,
                act.act,
                act.addressee,
                act.confidence,
                act.first_label,
                act.proposal,
            )
            for act in batch.output.dialogue_acts
        ]
        with self.workspace.connect(scope) as db:
            if claims:
                db.executemany(sql("save_claims"), claims)
            if acts:
                db.executemany(sql("save_acts"), acts)
            db.execute(sql("finish"), [batch.prompt_version, batch.trace_id, key])
            db.execute(sql("dequeue"), [key])


class LocalVersions:
    """Use immutable run-local defaults before the version registry is installed."""

    def __init__(self, workspace: Workspace) -> None:
        self.workspace = workspace

    def pinned(self, scope: RunScope, kind: str, name: str) -> str | None:
        with self.workspace.connect(scope) as db:
            db.execute(sql("local"))
            row = db.execute(sql("pinned"), [kind, name]).fetchone()
            return row[0] if row else None

    def pin_default(self, scope: RunScope, kind: str, name: str, body: str) -> str:
        with self.workspace.connect(scope) as db:
            row = db.execute(sql("pin"), [kind, name, body]).fetchone()
            if row is None:
                raise LookupError("Default version missing")
            return row[0]
