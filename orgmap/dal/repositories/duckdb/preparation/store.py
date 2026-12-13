"""Tier: DAL · Stage 2 · Publish the queue atomically and keep heavy aggregation in SQL."""

import json

from duckdb import DuckDBPyConnection

from orgmap.dal.interfaces.workspace import Workspace
from orgmap.dal.repositories.duckdb.preparation.constants import sql
from orgmap.shared.errors import ConfigurationError
from orgmap.shared.models.preparation import (
    Metadata,
    PairRequest,
    PreparationPlan,
    QueueEntry,
    Rendered,
)
from orgmap.shared.models.scope import RunScope


class DuckPreparation:
    def __init__(self, workspace: Workspace) -> None:
        self.workspace = workspace

    def _seeds(self, db: DuckDBPyConnection, scope: RunScope, plan: PreparationPlan) -> None:
        args = {"seed_set_id": str(scope.run_id), "accounts": sorted(set(plan.seeds))}
        db.execute(sql("seed_set"), args)
        db.execute(sql("seed_list"), dict(args, origin="input", weight=1.0))
        if plan.expansion:
            db.execute(
                sql("seed_list"),
                {
                    "seed_set_id": str(scope.run_id),
                    "accounts": sorted(set(plan.expansion)),
                    "origin": f"expansion round {plan.round}",
                    "weight": plan.expansion_weight,
                },
            )

    def publish(self, scope: RunScope, plan: PreparationPlan) -> int:
        with self.workspace.connect(scope) as db:
            db.execute(sql("schema"))
            if not db.execute(sql("ready")).fetchall()[0][0]:
                raise ConfigurationError("Complete ingestion before preparing a run")
            self._seeds(db, scope, plan)
            db.execute(sql("clear"))
            db.execute(sql("eligible"), {"skip_empty": plan.skip_empty, "noise": list(plan.noise)})
            db.execute(sql("meta"), {"minimum": plan.min_duration_s, "cutoff": plan.cutoff_date})
            db.execute(sql("order"))
            count = db.execute(sql("count")).fetchall()[0][0]
            size = plan.render_batch_size
            for start in range(1, count + 1, size):
                db.execute(sql("render"), {"first": start, "last": start + size - 1})
            db.execute(sql("pairs"))
            return count

    def queue(self, scope: RunScope, offset: int, limit: int) -> list[QueueEntry]:
        with self.workspace.connect(scope) as db:
            db.execute(sql("schema"))
            result = db.execute(sql("queue"), [limit, offset]).fetchall()
            return [
                QueueEntry(conversation_id=cid, pair_id=pair, position=pos, batch_date=day)
                for cid, pair, pos, day in result
            ]

    def metadata(self, scope: RunScope, conversation_id: str) -> Metadata | None:
        with self.workspace.connect(scope) as db:
            db.execute(sql("schema"))
            result = db.execute(sql("metadata"), [conversation_id]).fetchone()
            if not result:
                return None
            names = [column[0] for column in db.description]
            return Metadata.model_validate(dict(zip(names, result, strict=True)))

    def render(self, scope: RunScope, conversation_id: str) -> Rendered | None:
        with self.workspace.connect(scope) as db:
            db.execute(sql("schema"))
            result = db.execute(sql("rendered"), [conversation_id]).fetchone()
            if not result:
                return None
            cid, pair, pos, day, text, tags = result
            return Rendered(
                conversation_id=cid,
                pair_id=pair,
                position=pos,
                batch_date=day,
                rendered=text,
                tags=json.loads(tags),
            )

    def pair_slice(self, scope: RunScope, request: PairRequest) -> str:
        with self.workspace.connect(scope) as db:
            db.execute(sql("schema"))
            return db.execute(
                sql("pair_slice"),
                {
                    "a": request.account_a,
                    "b": request.account_b,
                    "start_at": request.window_start,
                    "end_at": request.window_end,
                    "start_char": request.offset,
                    "stop_char": request.offset + request.token_cap + 1,
                },
            ).fetchall()[0][0]
