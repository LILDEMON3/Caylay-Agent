"""Tier: Composition root · Register the run's ingress adapters without opening resources."""

from collections.abc import Callable

from fastapi import APIRouter

from orgmap.bl.ingestion.service import IngestionService
from orgmap.bl.ingestion.sync import FetchPolicy, FullyObserved, MetadataOnly
from orgmap.dal.gateways.sources.file import FileAdapter
from orgmap.dal.gateways.sources.http import CommunicationApiAdapter, TranscriptApiAdapter
from orgmap.dal.gateways.sources.normaliser import AutoNormaliser
from orgmap.dal.interfaces.ingestion import (
    CommunicationReader,
    TranscriptNormaliser,
    TranscriptReader,
)
from orgmap.dal.interfaces.workspace import Workspace
from orgmap.dal.repositories.duckdb.ingestion.store import IngestionStore
from orgmap.presentation.api.ingestion import router
from orgmap.shared.models.ingestion import IngestionSettings
from orgmap.shared.models.scope import RunScope
from orgmap.shared.registry import Registry


def build_service(workspace: Workspace) -> IngestionService:
    communications = Registry[CommunicationReader]()
    transcripts = Registry[TranscriptReader]()
    normalisers = Registry[TranscriptNormaliser]()
    policies = Registry[FetchPolicy]()
    communications.register("file")(FileAdapter)
    transcripts.register("file")(FileAdapter)
    communications.register("http")(CommunicationApiAdapter)
    transcripts.register("http")(TranscriptApiAdapter)
    normalisers.register("auto")(AutoNormaliser)
    policies.register("full")(FullyObserved)
    policies.register("none")(MetadataOnly)
    return IngestionService(
        lambda scope: IngestionStore(workspace, scope),
        IngestionSettings(),
        communications,
        transcripts,
        normalisers,
        policies,
    )


def build_handler(workspace: Workspace) -> Callable[[RunScope, dict], None]:
    return build_service(workspace).sync


def build_router(workspace: Workspace) -> APIRouter:
    return router(build_service(workspace))
