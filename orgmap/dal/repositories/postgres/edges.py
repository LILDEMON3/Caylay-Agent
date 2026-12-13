"""Tier: DAL · Back graph publication and streaming reads with the run's PostgreSQL schema."""

from collections.abc import Iterable, Iterator
from itertools import batched

from orgmap.dal.repositories.postgres import constants
from orgmap.dal.repositories.postgres.connections import PostgresConnections, statement
from orgmap.shared.constants import WorkspaceDefaults
from orgmap.shared.models.edge import Edge
from orgmap.shared.models.scope import RunScope


class PostgresEdges:
    def __init__(self, databases: PostgresConnections) -> None:
        self._db = databases

    def replace_layer(
        self, scope: RunScope, layer: str, params_hash: str, edges: Iterable[Edge]
    ) -> None:
        """One transaction covers deletion and every insert, including the empty layer."""
        key = dict(run_id=scope.run_id, layer=layer, params_hash=params_hash)
        with self._db.organization(scope) as conn:
            conn.execute(statement(constants.REMOVE_LAYER), key)
            for block in batched(edges, WorkspaceDefaults.EDGE_BATCH_SIZE):
                columns = {name: [getattr(e, name) for e in block] for name in Edge.model_fields}
                conn.execute(statement(constants.WRITE_EDGES), {**key, **columns})

    def iter_edges(self, scope: RunScope, layer: str, params_hash: str) -> Iterator[Edge]:
        key = dict(run_id=scope.run_id, layer=layer, params_hash=params_hash)
        with self._db.organization(scope) as conn:
            with conn.execute(
                statement(constants.READ_EDGES),
                key,
                execution_options={"yield_per": WorkspaceDefaults.EDGE_BATCH_SIZE},
            ) as result:
                for row in result.mappings():
                    yield Edge.model_validate(row)

    def count_edges(self, scope: RunScope, layer: str, params_hash: str) -> int:
        key = dict(run_id=scope.run_id, layer=layer, params_hash=params_hash)
        with self._db.organization(scope) as conn:
            return int(conn.execute(statement(constants.COUNT_EDGES), key).scalar_one())
