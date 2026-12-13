"""Tier: Composition root · Wire a lease-aware run workspace and the selected edge adapter."""

from collections.abc import Iterator
from contextlib import contextmanager

from orgmap.app.container import plan_storage
from orgmap.dal.interfaces.stores import EdgeStore
from orgmap.dal.interfaces.workspace import Workspace
from orgmap.dal.repositories import constants as adapters
from orgmap.dal.repositories.duckdb.edges import DuckDBEdges
from orgmap.dal.repositories.duckdb.workspace import VolumeWorkspace
from orgmap.dal.repositories.postgres import constants as sql
from orgmap.dal.repositories.postgres.connections import PostgresConnections, statement
from orgmap.dal.repositories.postgres.edges import PostgresEdges
from orgmap.shared.config import Settings
from orgmap.shared.errors import ConfigurationError, RunNotFoundError
from orgmap.shared.models.edge import Edge
from orgmap.shared.models.scope import RunScope


def build_workspace(db: PostgresConnections, settings: Settings) -> VolumeWorkspace:
    """Keep a takeover from interleaving between the lease check and DuckDB commit."""

    @contextmanager
    def commit_guard(scope: RunScope) -> Iterator[None]:
        with db.organization(scope) as connection:
            db.fence(connection, scope)
            if not connection.scalar(statement(sql.WORKSPACE_OPEN), {"run_id": scope.run_id}):
                raise RunNotFoundError("Intermediate workspace has expired or is unavailable")
            yield

    return VolumeWorkspace(settings, commit_guard)


def build_edges(
    workspace: Workspace, db: PostgresConnections, settings: Settings
) -> EdgeStore[Edge]:
    """Use the same selection for graph writes, reads and analytics."""
    backend = plan_storage(settings)["edges"]
    if backend.dialect == adapters.DUCKDB_DIALECT:
        return DuckDBEdges(workspace)
    if backend.dialect == adapters.POSTGRES_DIALECT:
        return PostgresEdges(db)
    raise ConfigurationError("No edge factory for the configured dialect")
