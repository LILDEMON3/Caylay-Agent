"""Tier: DAL · Read only quoted verdicts, batch origins and unanswered questions."""

import json
from uuid import uuid5

from orgmap.dal.interfaces.workspace import Workspace
from orgmap.shared.models.results import AssemblyInput, ChartPlan, Decision, Flag
from orgmap.shared.models.scope import RunScope
from orgmap.shared.sql.constants import DUCKDB

SQL = DUCKDB / "assembly"


class DuckResearchReader:
    def __init__(self, workspace: Workspace) -> None:
        self.workspace = workspace

    def read(self, scope: RunScope) -> AssemblyInput:
        with self.workspace.connect(scope) as db:
            sources = {
                (verdict, index): (conversation, start, offset, speaker, text)
                for verdict, index, conversation, start, offset, speaker, text in db.execute(
                    (SQL / "citations.sql").read_text()
                ).fetchall()
            }
            rows = db.execute((SQL / "decisions.sql").read_text())
            names = [column[0] for column in rows.description]
            decisions = []
            for row in rows.fetchall():
                data = dict(zip(names, row, strict=True))
                for key in ("evidence", "alternatives"):
                    data[key] = json.loads(data[key] or "[]")
                decision = Decision.model_validate(data)
                for index, quote in enumerate(decision.evidence):
                    source = sources.get((decision.verdict_id, index))
                    if not source or source[-1] != quote.quote or not quote.quote.strip():
                        raise ValueError("Accepted evidence no longer matches the transcript")
                    (
                        quote.conversation_id,
                        quote.conversation_start,
                        quote.start_offset_s,
                        quote.speaker_account,
                        _,
                    ) = source
                decisions.append(decision)
            rounds = dict(db.execute((SQL / "rounds.sql").read_text()).fetchall())
            pending = dict(db.execute((SQL / "pending.sql").read_text()).fetchall())
            aliases = dict(db.execute((SQL / "aliases.sql").read_text()).fetchall())
            coverage = db.execute((SQL / "coverage.sql").read_text()).fetchall()
            accounts = dict(db.execute((SQL / "accounts.sql").read_text()).fetchall())
            saved = db.execute((SQL / "chart.sql").read_text()).fetchone()
            return AssemblyInput(
                accounts=accounts,
                chart=ChartPlan.model_validate_json(saved[0]) if saved else None,
                partial_people={p for p, _, partial in coverage if partial},
                shadows={p for p, shadow, _ in coverage if shadow},
                aliases=aliases,
                decisions=decisions,
                seed_rounds=rounds,
                unresolved=pending,
            )

    def save_chart(self, scope: RunScope, chart: ChartPlan) -> None:
        with self.workspace.connect(scope) as db:
            db.execute((SQL / "save_chart.sql").read_text(), [chart.model_dump_json()])

    def request_review(self, scope: RunScope, flags: list[Flag]) -> bool:
        requested = False
        with self.workspace.connect(scope) as db:
            sql = (SQL / "conflict.sql").read_text()
            for flag in flags:
                detail = flag.model_dump_json()
                item = str(uuid5(scope.run_id, detail))
                args = [item, flag.person_id, flag.question, detail]
                if (
                    db.execute(sql, args).fetchone()
                    or db.execute((SQL / "unfinished.sql").read_text(), [item]).fetchone()
                ):
                    requested = True
        return requested
