"""Tier: Composition root · Register installed stage handlers in execution order."""

from typing import Any

from fastapi import APIRouter

from orgmap.app import ingestion, preparation
from orgmap.app.runtime import pipeline_service
from orgmap.app.storage import build_workspace
from orgmap.bl.pipeline.worker import StageHandler
from orgmap.dal.repositories.postgres.connections import PostgresConnections
from orgmap.shared.config import Settings
from orgmap.shared.models.scope import RunScope


def handlers(db: PostgresConnections, settings: Settings) -> dict[str, StageHandler]:
    pipeline = pipeline_service(db, settings, ())

    def check_run(scope: RunScope, payload: dict[str, Any]) -> None:
        pipeline.require_run(scope)

    workspace = build_workspace(db, settings)
    return {
        "check_run": check_run,
        "ingest": ingestion.build_handler(workspace),
        "prepare": preparation.build_handler(workspace),
    }


def routers(db: PostgresConnections, settings: Settings) -> list[APIRouter]:
    workspace = build_workspace(db, settings)
    return [ingestion.build_router(workspace), preparation.build_router(workspace)]
