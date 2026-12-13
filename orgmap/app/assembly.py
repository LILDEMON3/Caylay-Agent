"""Tier: Composition · The HTTP path has no agent dependencies or workspace reads."""

from collections.abc import Callable
from typing import Any

from fastapi import APIRouter

from orgmap.app.feedback import build_versions
from orgmap.app.research import build_handler as research_handler
from orgmap.bl.assembly.service import Assembly, Results
from orgmap.bl.assembly.tree import Policy
from orgmap.dal.interfaces.workspace import Workspace
from orgmap.dal.repositories.duckdb.assembly.reader import DuckResearchReader
from orgmap.dal.repositories.postgres.connections import PostgresConnections
from orgmap.dal.repositories.postgres.results import PostgresResults
from orgmap.presentation.api.assembly import router
from orgmap.shared.models.scope import RunScope


def build_handler(
    workspace: Workspace, db: PostgresConnections
) -> Callable[[RunScope, dict[str, Any]], None]:
    return Assembly(
        DuckResearchReader(workspace),
        PostgresResults(db),
        Policy(),
        research_handler(workspace, db),
    ).run


def build_router(workspace: Workspace, db: PostgresConnections) -> APIRouter:
    return router(Results(PostgresResults(db), build_versions(db)))
