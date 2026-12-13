"""Tier: DAL · Keep each research transaction on one fenced run volume."""

from collections.abc import Iterator
from contextlib import contextmanager
from functools import cache
from threading import Timer

import duckdb

from orgmap.dal.interfaces.research import ResearchSession
from orgmap.dal.interfaces.workspace import Workspace
from orgmap.dal.repositories.duckdb.extraction.statements import sql as extraction_sql
from orgmap.shared.errors import EvidenceUnavailable
from orgmap.shared.models.research import Data
from orgmap.shared.models.scope import RunScope
from orgmap.shared.sql.constants import DUCKDB

STATEMENTS = {file.stem: file for file in (DUCKDB / "research").glob("*.sql")}


@cache
def query(name: str) -> str:
    return STATEMENTS[name].read_text(encoding="utf-8")


class Session:
    def __init__(self, conn: duckdb.DuckDBPyConnection) -> None:
        self.conn = conn

    def rows(self, operation: str, **params: object) -> list[Data]:
        result = self.conn.execute(query(operation), params)
        columns = [field[0] for field in result.description]
        return [dict(zip(columns, row, strict=True)) for row in result.fetchall()]

    def write(self, operation: str, **params: object) -> None:
        if operation == "schema":
            # A run with zero extraction calls still needs the model usage ledger.
            self.conn.execute(extraction_sql("history"))
        self.conn.execute(query(operation), params or None)


class DuckResearch:
    def __init__(self, workspace: Workspace) -> None:
        self.workspace = workspace

    @contextmanager
    def transaction(self, scope: RunScope) -> Iterator[ResearchSession]:
        with self.workspace.connect(scope) as conn:
            yield Session(conn)

    def view(self, scope: RunScope, name: str, timeout: float, **params: object) -> list[Data]:
        if not name.startswith("v_"):
            raise ValueError("Expected a registered view")
        try:
            return self._read(scope, name, timeout, **params)
        except duckdb.CatalogException as exc:
            if "does not exist" not in str(exc):
                raise
            raise EvidenceUnavailable from exc
        except duckdb.IOException as exc:
            if "does not exist" not in str(exc) and "No such file" not in str(exc):
                raise
            raise EvidenceUnavailable from exc

    def _read(self, scope: RunScope, name: str, timeout: float, **params: object) -> list[Data]:
        with self.workspace.connect(scope, read_only=True) as conn:
            timer = Timer(timeout, conn.interrupt)
            timer.start()
            try:
                if (
                    name == "v_investigations"
                    and not conn.execute(query("has_investigations")).fetchone()
                ):
                    return []
                return Session(conn).rows(name, **params)
            finally:
                timer.cancel()
                timer.join()

    def audit(self, scope: RunScope, **params: object) -> None:
        # A rejected write rolls back. Its audit entry still needs a commit.
        with self.transaction(scope) as session:
            session.write("audit_schema")
            session.write("log_call", **params)
