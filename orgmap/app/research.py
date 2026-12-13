"""Tier: Composition root · Build a run-scoped service shared by agent and HTTP callers."""

from collections.abc import Callable

from fastapi import APIRouter

from orgmap.app.extract import build_llm
from orgmap.app.feedback import build_versions
from orgmap.app.graph import build_service as graph
from orgmap.app.preparation import build_service as preparation
from orgmap.app.storage import build_edges
from orgmap.app.tracing import get_tracer
from orgmap.bl.research.agents.runtime import Runtime
from orgmap.bl.research.contest import Review
from orgmap.bl.research.evaluation import Evaluation
from orgmap.bl.research.inspection import Inspection
from orgmap.bl.research.service import ResearchService
from orgmap.dal.gateways.agents.checkpoints import PostgresThreads
from orgmap.dal.gateways.agents.client import AgentClient, MCPSettings
from orgmap.dal.interfaces.workspace import Workspace
from orgmap.dal.repositories.duckdb.assembly.reader import DuckResearchReader
from orgmap.dal.repositories.duckdb.research_store import DuckResearch
from orgmap.dal.repositories.postgres.connections import PostgresConnections
from orgmap.dal.repositories.postgres.inference import RegistryAdmission
from orgmap.presentation.api.research import router
from orgmap.shared.config import load_settings
from orgmap.shared.llm_config import ModelSettings
from orgmap.shared.models.scope import RunScope
from orgmap.shared.research_config import ResearchPolicy


def build_service(workspace: Workspace, db: PostgresConnections) -> ResearchService:
    settings = load_settings()
    store = DuckResearch(workspace)
    inspection = Inspection(
        store,
        graph(workspace, build_edges(workspace, db, settings), get_tracer(settings)),
        preparation(workspace),
    )
    review = Review(store, build_versions(db), build_llm(workspace))
    return ResearchService(review, inspection, get_tracer(settings), ResearchPolicy())


def build_router(workspace: Workspace, db: PostgresConnections) -> APIRouter:
    return router(build_service(workspace, db))


def build_verdict(
    workspace: Workspace, db: PostgresConnections, before_request: Callable[[], None] | None = None
) -> Callable[[RunScope, str, str, str, str, str], dict]:
    return Evaluation(build_service(workspace, db), build_llm(workspace, before_request)).predict


def build_handler(
    workspace: Workspace,
    db: PostgresConnections,
    *,
    expand: Callable[[RunScope, dict], None] | None = None,
) -> Callable[[RunScope, dict], None]:
    settings = ModelSettings()
    return Runtime(
        build_service(workspace, db),
        AgentClient(
            settings, MCPSettings(), RegistryAdmission(load_settings(), settings.global_slots)
        ),
        PostgresThreads(db),
        DuckResearchReader(workspace),
        expand,
    ).run
