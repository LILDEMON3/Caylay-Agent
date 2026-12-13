"""Tier: Composition root · Inject run analytics, configurable edge publication and tracing."""

import tomllib
from collections.abc import Callable
from pathlib import Path

from orgmap.bl.graph.service import GraphService
from orgmap.dal.interfaces.stores import EdgeStore
from orgmap.dal.interfaces.workspace import Workspace
from orgmap.dal.repositories.duckdb.graph import DuckGraphStorage
from orgmap.shared.models.edge import Edge
from orgmap.shared.models.graph import GraphJob, GraphSettings
from orgmap.shared.models.scope import RunScope
from orgmap.shared.tracing import DisabledTracer, Tracer


def build_service(
    workspace: Workspace, edges: EdgeStore[Edge], tracer: Tracer | None = None
) -> GraphService:
    return GraphService(
        DuckGraphStorage(workspace), edges, GraphSettings(), tracer or DisabledTracer()
    )


def build_handler(
    workspace: Workspace, edges: EdgeStore[Edge], tracer: Tracer | None = None
) -> Callable[[RunScope, dict], None]:
    service = build_service(workspace, edges, tracer)
    with (Path(__file__).parents[2] / "config" / "graph.toml").open("rb") as source:
        defaults = GraphJob.model_validate(tomllib.load(source))

    def handle(scope: RunScope, payload: dict) -> None:
        options = {k: payload[k] for k in GraphJob.model_fields if k in payload}
        job = GraphJob.model_validate(options)
        if not job.act_version:
            job = defaults.model_copy(update={"queries": job.queries})
        service.build(scope, job)

    return handle
