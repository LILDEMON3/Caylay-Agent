"""Tier: DAL · Keep the last complete verification result readable during regrading."""

import json
from collections.abc import Iterator
from functools import cache
from uuid import uuid5

from orgmap.dal.interfaces.workspace import Workspace
from orgmap.shared.models.scope import RunScope
from orgmap.shared.models.verification import Assessment, RawClaim, SourceSegment
from orgmap.shared.sql.constants import DUCKDB


@cache
def sql(name: str) -> str:
    return (DUCKDB / "verification" / (name + ".sql")).read_text(encoding="utf-8")


class Grades:
    def __init__(self, workspace: Workspace) -> None:
        self.workspace = workspace

    def begin(self, scope: RunScope) -> None:
        with self.workspace.connect(scope) as db:
            db.execute(sql("begin"))

    def conversations(self, scope: RunScope) -> Iterator[str]:
        position = -1
        while True:
            with self.workspace.connect(scope) as db:
                page = db.execute(sql("conversations"), [position]).fetchall()
            if not page:
                return
            position = page[-1][0]
            for _, conversation_id in page:
                yield conversation_id

    def claims(self, scope: RunScope, conversation_id: str) -> list[RawClaim]:
        with self.workspace.connect(scope) as db:
            rows = db.execute(sql("claims"), [conversation_id]).fetchall()
        return [
            RawClaim(
                claim_id=row[0],
                source=row[1],
                section=row[2],
                type=row[3],
                subject=row[4],
                object=row[5],
                value=row[6],
                strength=row[7],
                evidence=json.loads(row[8]),
                note=row[9],
            )
            for row in rows
        ]

    def segments(
        self, scope: RunScope, conversation_id: str, timeline: bool
    ) -> list[SourceSegment]:
        with self.workspace.connect(scope) as db:
            rows = db.execute(
                sql("timeline" if timeline else "local"), [conversation_id]
            ).fetchall()
        return [
            SourceSegment(
                msg_id=row[0], text=row[1], speaker_account=row[2], conversation_id=row[3]
            )
            for row in rows
        ]

    def save(self, scope: RunScope, assessments: list[Assessment]) -> None:
        grades = [
            (item.claim_id, item.grade, item.strength, item.checker_result, item.reject_reason)
            for item in assessments
        ]
        evidence = [
            (
                str(uuid5(scope.run_id, f"{item.claim_id}/{index}")),
                item.claim_id,
                quote.msg_id,
                quote.start_char,
                quote.end_char,
                quote.quote,
                quote.match,
                quote.score,
            )
            for item in assessments
            for index, quote in enumerate(item.evidence)
        ]
        with self.workspace.connect(scope) as db:
            if grades:
                db.executemany(sql("grades"), grades)
            if evidence:
                db.executemany(sql("evidence"), evidence)

    def publish(self, scope: RunScope) -> None:
        with self.workspace.connect(scope) as db:
            db.execute(sql("publish"))

    def metrics(self, scope: RunScope) -> list[dict]:
        with self.workspace.connect(scope) as db:
            if db.execute(sql("exists")).fetchone() != (1,):
                return []
            db.execute(sql("metrics"))
            names = [column[0] for column in db.description]
            return [dict(zip(names, row, strict=True)) for row in db.fetchall()]
