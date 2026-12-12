"""Tier: BL · Graph stage · Reproduce graph summaries from scoped, versioned evidence."""

import json
from hashlib import sha256
from time import perf_counter

import structlog

from orgmap.bl.graph.catalogue import TOOLS, resolve
from orgmap.bl.graph.hierarchy import edmonds_tree as edmonds_tree
from orgmap.bl.graph.network import Network
from orgmap.dal.interfaces.graph import GraphStorage
from orgmap.dal.interfaces.stores import EdgeStore
from orgmap.shared import graph_constants as c
from orgmap.shared.logging import log_context
from orgmap.shared.models.edge import Edge
from orgmap.shared.models.graph import GraphJob, GraphQuery, GraphResult, GraphSettings, Snapshot
from orgmap.shared.models.scope import RunScope
from orgmap.shared.tracing import Tracer


def _digest(value: object) -> str:
    return sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def _edge_digest(edges: list[Edge]) -> str:
    """Hash incrementally. Serializing a second full edge list defeats the memory guard."""
    h = sha256()
    for edge in edges:
        h.update(edge.model_dump_json().encode())
    return h.hexdigest()


def _fingerprint(data: Snapshot) -> str:
    h = sha256((data.edge_hash or _edge_digest(data.edges)).encode())
    for k, v in data.observations.items():
        h.update(_digest([k, v.model_dump()]).encode())
    h.update(
        _digest(
            [data.seeds, data.accepted, data.act_version, data.working_hours, data.pair_total]
        ).encode()
    )
    return h.hexdigest()


class GraphService:
    def __init__(
        self, storage: GraphStorage, edges: EdgeStore[Edge], settings: GraphSettings, tracer: Tracer
    ) -> None:
        self.storage, self.edges = storage, edges
        self.settings, self.tracer = settings, tracer

    def _load(self, scope: RunScope, q: GraphQuery) -> Snapshot:
        """Release workspace ownership before calling either pluggable edge backend."""
        selection = q.model_dump(
            include={"layer", "radius", "seeds", "accepted", "month", "combination"}
        )
        if q.radius:
            selection["account"] = q.account
        key = _digest([selection, self.settings.min_conversations])
        data = self.storage.snapshot(scope, q, self.settings, key)
        layer = str(q.layer)
        if data.edge_hash:
            edges = list(self.edges.iter_edges(scope, layer, data.edge_hash))
            # PostgreSQL collation may differ from the workspace byte ordering.
            edges.sort(key=lambda edge: (edge.src, edge.dst))
            if _edge_digest(edges) != data.edge_hash:
                raise ValueError("Published graph edges are missing or changed. Rebuild the graph")
            return data.model_copy(update={"edges": edges})
        edge_hash = _edge_digest(data.edges)
        self.edges.replace_layer(scope, layer, edge_hash, data.edges)
        self.storage.publish(scope, key, edge_hash, data.revision)
        return data.model_copy(update={"edge_hash": edge_hash})

    def build(self, scope: RunScope, job: GraphJob) -> None:
        with self.tracer.span("graph.aggregate"):
            self.storage.aggregate(scope, job, self.settings)
            for layer in c.LAYERS:
                q = GraphQuery(tool="leiden", layer=layer)
                data = self._load(scope, q)
                if layer == "comms":
                    groups = Network(data, q, self.settings).communities
                    self.storage.communities(scope, data.revision, groups)
                del data
        for request in job.queries:
            self.query(scope, request)

    def query(self, scope: RunScope, query: GraphQuery) -> GraphResult:
        start = perf_counter()
        q = resolve(query)
        params = {
            "query": q.model_dump(),
            "settings": self.settings.model_dump(),
            "version": c.GRAPH_VERSION,
        }
        key = _digest(params)
        with (
            self.tracer.span("graph." + q.tool) as trace,
            log_context(scope, stage="graph", person_id=q.account, trace_id=trace),
        ):
            log = structlog.get_logger().bind(tool=q.tool, params_hash=key)
            cached = self.storage.cached(scope, key)
            if cached:
                log.info(
                    "graph.tool",
                    graph_hash=cached.graph_hash,
                    outcome="cached",
                    duration_ms=(perf_counter() - start) * 1000,
                )
                return cached
            if q.tool == "rank_over_time":
                revision = self.storage.revision(scope)
                result = self._months(scope, q, params)
                if revision != self.storage.revision(scope):
                    raise ValueError("Graph changed during monthly comparisons. Retry the query")
                self.storage.cache(scope, key, revision, result)
            elif q.tool in c.DOSSIER_RANKS and q.radius is None:
                result = self._rank(scope, q, params)
            else:
                result, revision = self._compute(scope, q, params)
                self.storage.cache(scope, key, revision, result)
            log.info(
                "graph.tool",
                graph_hash=result.graph_hash,
                outcome="computed",
                duration_ms=(perf_counter() - start) * 1000,
            )
            return result

    def _rank(self, scope: RunScope, q: GraphQuery, params: dict) -> GraphResult:
        """Reuse one directional solve across all dossier lookups in this population."""
        request = q.model_copy(update={"account": None, "other": None, "top_n": c.DEFAULT_TOP_N})
        canonical = {**params, "query": request.model_dump()}
        key = _digest(["distribution", canonical])
        full = self.storage.cached(scope, key)
        if full is None:
            full, revision = self._compute(scope, request, canonical, keep_all_ranks=True)
            self.storage.cache(scope, key, revision, full)
        if q.account and q.account not in full.observations:
            raise ValueError("Account outside graph scope. Choose an ego radius")
        rows = (
            [r for r in full.rows if r["account"] == q.account]
            if q.account
            else full.rows[: q.top_n]
        )
        names = {r["account"] for r in rows} | {q.account}
        return full.model_copy(
            update={
                "rows": rows,
                "parameters": {**full.parameters, **params},
                "observations": {k: v for k, v in full.observations.items() if k in names},
            }
        )

    def _compute(
        self, scope: RunScope, q: GraphQuery, params: dict, *, keep_all_ranks: bool = False
    ) -> tuple[GraphResult, str]:
        data = self._load(scope, q)
        starter = None
        hashes = [_fingerprint(data)]
        if q.tool == "contact_profile":
            starter = self._load(scope, q.model_copy(update={"layer": "starter"}))
            if starter.revision != data.revision:
                raise ValueError("Graph changed during contact profile. Retry the query")
            hashes.append(_fingerprint(starter))
        net = Network(data, q, self.settings, starter, keep_all_ranks)
        if q.account and q.account not in net.index:
            raise ValueError("Account outside graph scope. Choose an ego radius")
        if q.other and q.other not in net.index:
            raise ValueError("Second account outside graph scope. Widen the scope")
        if q.tool in ("tree_checks", "edmonds_tree"):
            references = {name for e in q.managers for name in (e.manager, e.report)}
            if references.difference(net.names):
                raise ValueError("Include all manager candidates in the graph scope")
            hashes.append(_digest([e.model_dump() for e in q.managers]))
        rows, details = TOOLS[q.tool](net)
        ids = {r.get(k) for r in rows for k in ("account", "other", "manager")}
        ids.update([q.account, q.other])
        observation = {k: v for k, v in data.observations.items() if keep_all_ranks or k in ids}
        details.update(
            nodes=len(net.names),
            edges=len(data.edges),
            partial_accounts=sum(o.lower_bound for o in data.observations.values()),
        )
        return GraphResult(
            tool=q.tool,
            layer=str(q.layer),
            graph_hash=_digest(hashes),
            parameters={
                **params,
                "act_version": data.act_version,
                "seeds": data.seeds,
                "accepted": data.accepted,
            },
            observations=observation,
            rows=rows,
            details=details,
        ), data.revision

    def _months(self, scope: RunScope, q: GraphQuery, params: dict) -> GraphResult:
        rows, hashes = [], []
        for month in sorted(set(q.months)):
            request = q.model_copy(
                update={"tool": q.metric, "months": [], "metric": None, "month": month}
            )
            result = self.query(scope, request)
            hashes.append(result.graph_hash)
            rows.append(
                {
                    "month": month,
                    "graph_hash": result.graph_hash,
                    "rows": result.rows,
                    "details": result.details,
                    "observations": {k: v.model_dump() for k, v in result.observations.items()},
                }
            )
        return GraphResult(
            tool=q.tool,
            layer=str(q.layer),
            graph_hash=_digest(hashes),
            parameters={
                **params,
                "seeds": result.parameters["seeds"],
                "accepted": result.parameters["accepted"],
                "act_version": result.parameters["act_version"],
            },
            observations={},
            rows=rows,
        )
