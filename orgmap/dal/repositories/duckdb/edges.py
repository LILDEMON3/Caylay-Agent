"""Tier: DAL · Publish bounded blocks of column arrays in a single DuckDB transaction."""

from collections.abc import Iterable, Iterator
from functools import cache
from itertools import batched
from pathlib import Path

from orgmap.dal.interfaces.workspace import Workspace
from orgmap.dal.repositories.duckdb import constants
from orgmap.shared.constants import WorkspaceDefaults
from orgmap.shared.models.edge import Edge
from orgmap.shared.models.scope import RunScope


@cache
def query(path: Path) -> str:
    return path.read_text(encoding="utf-8")


class DuckDBEdges:
    def __init__(self, workspace: Workspace) -> None:
        self._workspace = workspace

    def replace_layer(
        self, scope: RunScope, layer: str, params_hash: str, edges: Iterable[Edge]
    ) -> None:
        """An interrupted producer must leave the previous layer visible."""
        with self._workspace.connect(scope) as conn:
            conn.execute(query(constants.CREATE_EDGES))
            conn.execute(query(constants.REMOVE_LAYER), [layer, params_hash])
            for block in batched(edges, WorkspaceDefaults.EDGE_BATCH_SIZE):
                conn.execute(
                    query(constants.WRITE_EDGES),
                    [
                        layer,
                        params_hash,
                        [e.src for e in block],
                        [e.dst for e in block],
                        [e.weight for e in block],
                        [e.n for e in block],
                        [e.minutes for e in block],
                    ],
                )

    def iter_edges(self, scope: RunScope, layer: str, params_hash: str) -> Iterator[Edge]:
        with self._workspace.connect(scope) as conn:
            conn.execute(query(constants.CREATE_EDGES))
            conn.execute(query(constants.READ_EDGES), [layer, params_hash])
            while rows := conn.fetchmany(WorkspaceDefaults.EDGE_BATCH_SIZE):
                for src, dst, weight, n, minutes in rows:
                    yield Edge(src=src, dst=dst, weight=weight, n=n, minutes=minutes)

    def count_edges(self, scope: RunScope, layer: str, params_hash: str) -> int:
        with self._workspace.connect(scope) as conn:
            conn.execute(query(constants.CREATE_EDGES))
            row = conn.execute(query(constants.COUNT_EDGES), [layer, params_hash]).fetchone()
            return int(row[0]) if row else 0
