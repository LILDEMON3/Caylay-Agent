"""Tier: Composition root · Register installed stage handlers in execution order."""

from typing import Any

from fastapi import APIRouter

from orgmap.app.runtime import pipeline_service
from orgmap.bl.pipeline.worker import StageHandler
from orgmap.dal.repositories.postgres.connections import PostgresConnections
from orgmap.shared.config import Settings
from orgmap.shared.models.scope import RunScope


def handlers(db: PostgresConnections, settings: Settings) -> dict[str, StageHandler]:
    pipeline = pipeline_service(db, settings, ())

    def check_run(scope: RunScope, payload: dict[str, Any]) -> None:
        pipeline.require_run(scope)

    return {"check_run": check_run}


def routers(db: PostgresConnections, settings: Settings) -> list[APIRouter]:
    return []
