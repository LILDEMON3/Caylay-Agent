"""Tier: DAL · Aggregate the mention signals inside the run database, never raw timelines."""

from orgmap.dal.interfaces.workspace import Workspace
from orgmap.dal.repositories.duckdb.entities.statements import sql
from orgmap.shared.entity_config import EntitySettings
from orgmap.shared.models.entities import Grouping, Mention
from orgmap.shared.models.scope import RunScope


class EntitySignals:
    def __init__(self, workspace: Workspace) -> None:
        self.workspace = workspace

    def mentions(self, scope: RunScope) -> list[Mention]:
        with self.workspace.connect(scope) as db:
            rows = db.execute(sql("read")).fetchall()
        return [
            Mention(
                mention_id=row[0],
                surface_text=row[1],
                unit_hint=row[2],
                function_hint=row[3],
                level_hint=row[4],
            )
            for row in rows
        ]

    def publish(self, scope: RunScope, groups: list[Grouping], settings: EntitySettings) -> None:
        with self.workspace.connect(scope) as db:
            db.execute(sql("setup"))
            if groups:
                db.executemany(
                    sql("insert"),
                    [(m.mention_id, m.cluster_id, m.surface_key, m.cluster_key) for m in groups],
                )
            db.execute(sql("mentions"))
            db.execute(sql("accounts"), [settings.contact_limit])
            db.execute(sql("names"), [settings.name_similarity])
            db.execute(sql("nearby"), [settings.nearby_hours])
            db.execute(sql("shared"))
            db.execute(sql("candidates"))
