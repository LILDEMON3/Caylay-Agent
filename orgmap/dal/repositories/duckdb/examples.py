"""Tier: DAL · Look up live evidence without copying transcripts into the optimizer ledger."""

from orgmap.dal.interfaces.workspace import Workspace
from orgmap.shared.models.scope import RunScope
from orgmap.shared.models.verification import SourceSegment
from orgmap.shared.sql.constants import DUCKDB

SQL = DUCKDB / "examples"


class DuckExamples:
    def __init__(self, workspace: Workspace) -> None:
        self.workspace = workspace

    def identify(self, scope: RunScope, msg_id: str) -> tuple[str, str, str] | None:
        with self.workspace.connect(scope) as conn:
            row = conn.execute((SQL / "identify_example.sql").read_text(), [msg_id]).fetchone()
            return (row[0], row[1], row[2]) if row else None

    def segments(self, scope: RunScope, conversation_id: str) -> list[SourceSegment]:
        with self.workspace.connect(scope) as conn:
            rows = conn.execute((SQL / "example_segments.sql").read_text(), [conversation_id])
            keys = [col[0] for col in rows.description]
            return [
                SourceSegment.model_validate(dict(zip(keys, row, strict=True)))
                for row in rows.fetchall()
            ]
