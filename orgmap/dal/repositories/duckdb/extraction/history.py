"""Tier: DAL · The workspace supplies the tenant boundary for cache hits and usage reports."""

from orgmap.dal.interfaces.workspace import Workspace
from orgmap.dal.repositories.duckdb.extraction.statements import sql
from orgmap.shared.models.llm import Attempt, CacheKey
from orgmap.shared.models.scope import RunScope


class ModelHistory:
    def __init__(self, workspace: Workspace) -> None:
        self.workspace = workspace

    def lookup(self, scope: RunScope, key: CacheKey) -> str | None:
        with self.workspace.connect(scope) as db:
            db.execute(sql("history"))
            row = db.execute(
                sql("lookup"), [key.model, key.prompt_version, key.input_hash]
            ).fetchone()
            return row[0] if row else None

    def record(self, scope: RunScope, call: Attempt) -> None:
        result = call.response
        with self.workspace.connect(scope) as db:
            db.execute(
                sql("record"),
                [
                    str(scope.run_id),
                    call.purpose,
                    call.key.model,
                    call.key.prompt_version,
                    call.key.input_hash,
                    result.input_tokens if result else None,
                    result.output_tokens if result else None,
                    call.latency_ms,
                    call.cost,
                    result.content if result else None,
                    call.error,
                    call.trace_id,
                ],
            )

    def usage(self, scope: RunScope) -> list[dict]:
        with self.workspace.connect(scope) as db:
            db.execute(sql("history"))
            db.execute(sql("usage"))
            return [
                dict(zip([col[0] for col in db.description], row, strict=True))
                for row in db.fetchall()
            ]
