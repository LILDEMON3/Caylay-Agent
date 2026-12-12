"""Tier: Composition root · Register installed stage handlers in execution order."""

from fastapi import APIRouter

from orgmap.bl.pipeline.worker import StageHandler
from orgmap.dal.repositories.postgres.connections import PostgresConnections
from orgmap.shared.config import Settings


def handlers(db: PostgresConnections, settings: Settings) -> dict[str, StageHandler]:
    return {}


def routers(db: PostgresConnections, settings: Settings) -> list[APIRouter]:
    return []
