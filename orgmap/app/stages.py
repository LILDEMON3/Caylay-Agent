"""Tier: Composition root · Register installed stage handlers in execution order."""

from typing import Any

from fastapi import APIRouter

from orgmap.app import (
    assembly,
    extract,
    feedback,
    graph,
    ingestion,
    optimization,
    preparation,
    research,
    resolve,
    verify,
)
from orgmap.app.runtime import pipeline_service
from orgmap.app.storage import build_edges, build_workspace
from orgmap.app.tracing import get_tracer
from orgmap.bl.pipeline.worker import StageHandler
from orgmap.dal.repositories.postgres.connections import PostgresConnections
from orgmap.shared.config import Settings
from orgmap.shared.models.scope import RunScope


def handlers(db: PostgresConnections, settings: Settings) -> dict[str, StageHandler]:
    pipeline = pipeline_service(db, settings, ())

    def check_run(scope: RunScope, payload: dict[str, Any]) -> None:
        pipeline.require_run(scope)

    workspace = build_workspace(db, settings)
    graph_handler = graph.build_handler(
        workspace, build_edges(workspace, db, settings), get_tracer(settings)
    )
    evidence: dict[str, StageHandler] = {
        "ingest": ingestion.build_handler(workspace),
        "prepare": preparation.build_handler(workspace),
        "graph": graph_handler,
        "extract": extract.build_handler(workspace, feedback.build_versions(db)),
        # The act graph depends on the extractor labeling the individual messages.
        "act_graph": graph_handler,
        "verify": verify.build_handler(workspace),
        "resolve": resolve.build_handler(workspace),
    }

    def expand(scope: RunScope, payload: dict[str, Any]) -> None:
        """Reuse the original scoped evidence stages after each accepted expansion."""
        for name, handler in evidence.items():
            with get_tracer(settings).span("expansion." + name):
                handler(scope, payload.copy())

    return {
        "check_run": check_run,
        **evidence,
        "research": research.build_handler(workspace, db, expand=expand),
        "assemble": assembly.build_handler(workspace, db),
        "optimize": optimization.build_handler(workspace, db),
    }


def routers(db: PostgresConnections, settings: Settings) -> list[APIRouter]:
    workspace = build_workspace(db, settings)
    return [
        ingestion.build_router(workspace),
        preparation.build_router(workspace),
        extract.build_router(workspace, db),
        verify.build_router(workspace, db),
        research.build_router(workspace, db),
        assembly.build_router(workspace, db),
        feedback.build_router(workspace, db),
        optimization.build_router(workspace, db),
    ]
