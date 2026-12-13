"""Tier: DAL · Only reduced pairs and per-account coverage cross the SQL boundary."""

import json
from functools import cache

from duckdb import DuckDBPyConnection

from orgmap.dal.interfaces.workspace import Workspace
from orgmap.shared import graph_constants as c
from orgmap.shared.models.edge import Edge
from orgmap.shared.models.graph import (
    GraphJob,
    GraphQuery,
    GraphResult,
    GraphSettings,
    Observation,
    Snapshot,
)
from orgmap.shared.models.scope import RunScope
from orgmap.shared.sql.constants import DUCKDB


@cache
def _sql(name: str) -> str:
    return (DUCKDB / "graph" / f"{name}.sql").read_text(encoding="utf8")


def _one(db: DuckDBPyConnection, name: str, *args: object) -> tuple:
    row = db.execute(_sql(name), list(args)).fetchone()
    if row is None:
        raise ValueError("Missing graph state. Rebuild graph layers for this run")
    return row


def _observations(db: DuckDBPyConnection, period: str) -> dict[str, Observation]:
    return {
        name: Observation(
            observation=status,
            first_queried_batch=batch,
            visible_share=1.0 if status == "full" else None,
            lower_bound=status != "full",
            observed_conversations=count,
            seed_conversations=seed_count,
            distinct_seeds=distinct,
            observed_contacts=contacts,
            in_scope_share=share,
        )
        for name, status, batch, count, seed_count, distinct, contacts, share in db.execute(
            _sql("observations"), [period]
        ).fetchall()
    }


def _bound(db: DuckDBPyConnection, query: GraphQuery, settings: GraphSettings) -> None:
    nodes, edges, ids = _one(db, "estimate")
    estimate = nodes * c.NODE_BYTES + (edges + len(query.managers)) * c.EDGE_BYTES + ids
    if query.tool == "contact_profile":
        estimate *= 2
    if query.tool == "community_stability":
        estimate += nodes * nodes * c.PAIR_BYTES // 2
    if query.tool in ("tree_checks", "edmonds_tree") and nodes > settings.small_graph:
        raise ValueError("Manager tree exceeds small_graph. Narrow the candidate pool")
    if estimate > settings.memory_mib * c.MIB:
        raise MemoryError(
            f"{nodes} nodes and {edges} edges need an estimated {estimate} bytes. "
            "Narrow seeds, choose an ego radius or increase min_conversations"
        )


def _scope(db: DuckDBPyConnection, q: GraphQuery, settings: GraphSettings) -> list[str]:
    db.execute(_sql("scope"), {"seeds": q.seeds})
    accepted = db.execute(
        _sql("accepted"), {"accepted": q.accepted, "include_expansion": q.seeds is None}
    ).fetchall()
    db.execute(
        _sql("anchors"),
        {"ego": q.account if q.radius else None, "accepted": [k for (k,) in accepted]},
    )
    for _ in range(q.radius or c.DEFAULT_RADIUS):
        db.execute(_sql("expand"), [q.month or ""])
    weights = q.combination if q.layer == "combined" else {q.layer: 1}
    db.execute(
        _sql("select"),
        {
            "period": q.month or "",
            "combination": json.dumps(weights),
            "min_count": settings.min_conversations,
        },
    )
    _bound(db, q, settings)
    return [k for (k,) in accepted]


class DuckGraphStorage:
    def __init__(self, workspace: Workspace) -> None:
        self.workspace = workspace

    def aggregate(self, scope: RunScope, job: GraphJob, settings: GraphSettings) -> None:
        """Make the cache reset, new generation and rebuilt layers one transaction."""
        with self.workspace.connect(scope) as db:
            db.execute(_sql("schema"))
            if job.act_version:
                db.execute(_sql("version"), [job.act_version, json.dumps(job.act_weights)])
                if json.loads(_one(db, "lookup", job.act_version)[0]) != job.act_weights:
                    raise ValueError("Act weights changed without a new version")
            for name in ("comms", "starter", "endpoints"):
                db.execute(_sql(name))
            db.execute(_sql("time"), [settings.work_start, settings.work_end])
            if job.act_version and _one(db, "acts_present")[0]:
                db.execute(_sql("acts"), [job.act_version])
            db.execute(_sql("revision"), [job.act_version])

    def revision(self, scope: RunScope) -> str:
        with self.workspace.connect(scope) as db:
            return _one(db, "status")[0]

    def snapshot(
        self, scope: RunScope, query: GraphQuery, settings: GraphSettings, key: str
    ) -> Snapshot:
        """Bound the input before opening the ordered edge cursor."""
        with self.workspace.connect(scope) as db:
            revision, version = _one(db, "status")
            accepted = _scope(db, query, settings)
            period = query.month or ""
            observations = _observations(db, period)
            seeds = [row[0] for row in db.execute(_sql("seeds")).fetchall()]
            working, total = 0, 0
            if query.account and query.other:
                pair = sorted([query.account, query.other])
                hours = db.execute(_sql("hours"), [period, *pair]).fetchone()
                if hours:
                    working, total = hours
            edges: list[Edge] = []
            published = db.execute(_sql("published"), [key]).fetchone()
            if not published:
                cursor = db.execute(_sql("stream"))
                while batch := cursor.fetchmany(c.BATCH_SIZE):
                    edges.extend(
                        Edge(src=a, dst=b, weight=w, n=n, minutes=m) for a, b, w, n, m in batch
                    )
            return Snapshot(
                revision=revision,
                act_version=version,
                observations=observations,
                seeds=seeds,
                accepted=accepted,
                edges=edges,
                edge_hash=published[0] if published else None,
                working_hours=working,
                pair_total=total,
            )

    def publish(self, scope: RunScope, key: str, edge_hash: str, revision: str) -> None:
        with self.workspace.connect(scope) as db:
            db.execute(_sql("publish"), [key, edge_hash, revision])

    def cached(self, scope: RunScope, key: str) -> GraphResult | None:
        with self.workspace.connect(scope) as db:
            row = db.execute(_sql("cached"), [key]).fetchone()
            return GraphResult.model_validate_json(row[0]) if row else None

    def cache(self, scope: RunScope, key: str, revision: str, result: GraphResult) -> None:
        with self.workspace.connect(scope) as db:
            db.execute(
                _sql("cache"), [key, result.tool, result.layer, result.model_dump_json(), revision]
            )

    def communities(self, scope: RunScope, revision: str, groups: dict[str, int]) -> None:
        with self.workspace.connect(scope) as db:
            if revision != _one(db, "status")[0]:
                raise ValueError("Graph changed during community detection. Rebuild the graph")
            db.execute(_sql("communities"), [json.dumps(groups)])
