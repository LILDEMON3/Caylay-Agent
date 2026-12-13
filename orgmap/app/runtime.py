"""Tier: Composition root · Bind the API and worker to the same queue implementation."""

from collections.abc import Iterable

from orgmap.app.feedback import build_versions
from orgmap.bl.pipeline.service import PipelineService
from orgmap.dal.repositories.postgres.connections import PostgresConnections
from orgmap.dal.repositories.postgres.queue import PostgresQueue
from orgmap.dal.repositories.postgres.runs import PostgresRuns
from orgmap.shared.config import Settings


def pipeline_service(
    db: PostgresConnections, settings: Settings, stages: Iterable[str]
) -> PipelineService:
    return PipelineService(
        PostgresRuns(db, normal_ttl=settings.workspace_ttl_s, recovery_ttl=settings.recovery_ttl_s),
        PostgresQueue(db),
        stages,
        settings.worker.max_attempts,
        build_versions(db).active,
    )
