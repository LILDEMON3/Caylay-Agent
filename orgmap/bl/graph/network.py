"""Tier: BL · Graph stage · Build sparse representations only when a tool needs them."""

from dataclasses import dataclass
from functools import cached_property

import igraph as ig  # type: ignore[import-untyped]
import leidenalg  # type: ignore[import-untyped]
import networkx as nx  # type: ignore[import-untyped]
from scipy import sparse  # type: ignore[import-untyped]

from orgmap.shared.models.graph import GraphQuery, GraphSettings, Snapshot


@dataclass
class Network:
    data: Snapshot
    query: GraphQuery
    config: GraphSettings
    starter: Snapshot | None = None
    keep_all_ranks: bool = False

    @cached_property
    def names(self) -> list[str]:
        return sorted(self.data.observations)

    @cached_property
    def index(self) -> dict[str, int]:
        return {name: i for i, name in enumerate(self.names)}

    @cached_property
    def graph(self) -> ig.Graph:
        edges = self.data.edges
        return ig.Graph(
            n=len(self.names),
            directed=True,
            edges=[(self.index[e.src], self.index[e.dst]) for e in edges],
            edge_attrs={"weight": [e.weight for e in edges]},
        )

    @cached_property
    def small(self) -> nx.DiGraph:
        if self.large:
            raise ValueError("Narrow the candidate pool for this NetworkX calculation")
        graph = nx.DiGraph()
        graph.add_nodes_from(self.names)
        graph.add_weighted_edges_from((e.src, e.dst, e.weight) for e in self.data.edges)
        return graph

    @property
    def large(self) -> bool:
        return len(self.names) > self.config.small_graph

    @cached_property
    def matrix(self) -> sparse.csr_matrix:
        rows = [self.index[edge.src] for edge in self.data.edges]
        cols = [self.index[edge.dst] for edge in self.data.edges]
        return sparse.csr_matrix(
            (self.graph.es["weight"], (rows, cols)), shape=(len(self.names), len(self.names))
        )

    @property
    def account(self) -> str:
        if self.query.account is None or self.query.account not in self.index:
            raise ValueError("Choose an account in the graph scope")
        return self.query.account

    @property
    def other(self) -> str:
        if self.query.other is None or self.query.other not in self.index:
            raise ValueError("Choose another account in the graph scope")
        return self.query.other

    def partition(self, resolution: float, seed: int) -> list[int]:
        if not self.data.edges:
            return list(range(len(self.names)))
        groups = leidenalg.find_partition(
            self.graph,
            leidenalg.RBConfigurationVertexPartition,
            resolution_parameter=resolution,
            weights="weight",
            seed=seed,
        )
        return groups.membership

    @cached_property
    def communities(self) -> dict[str, int]:
        groups = self.partition(self.query.resolution, self.config.random_seed)
        return dict(zip(self.names, groups, strict=True))

    def ranked(self, scores: dict[str, float], **columns: dict) -> tuple[list[dict], dict]:
        keys = sorted(scores, key=lambda k: (-scores[k], k))
        if not self.keep_all_ranks:
            keys = keys[: self.query.top_n]
        return [
            {
                "account": k,
                "score": float(scores[k]),
                "rank": rank,
                **{n: col[k] for n, col in columns.items()},
            }
            for rank, k in enumerate(keys, 1)
        ], {}

    def selected(self) -> list[str]:
        return [self.account] if self.query.account else self.names


type Output = tuple[list[dict], dict]
