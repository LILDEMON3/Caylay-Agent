"""Tier: Composition root · Reuse the audited provider across pipeline and evaluation calls."""

from collections.abc import Callable

from fastapi import APIRouter

from orgmap.app.tracing import get_tracer
from orgmap.bl.extraction.service import Extractor, Predictor, Usage
from orgmap.dal.gateways.llm.client import StructuredClient
from orgmap.dal.interfaces.extraction import VersionSource
from orgmap.dal.interfaces.llm import LLMClient
from orgmap.dal.interfaces.workspace import Workspace
from orgmap.dal.repositories.duckdb.extraction.history import ModelHistory
from orgmap.dal.repositories.duckdb.extraction.store import ConversationStore, LocalVersions
from orgmap.dal.repositories.postgres.connections import PostgresConnections
from orgmap.dal.repositories.postgres.inference import RegistryAdmission
from orgmap.presentation.api.extraction import usage_router
from orgmap.shared.config import load_settings
from orgmap.shared.llm_config import ModelSettings
from orgmap.shared.models.scope import RunScope


def build_llm(workspace: Workspace, before_request: Callable[[], None] | None = None) -> LLMClient:
    settings = ModelSettings()
    return StructuredClient(
        settings,
        ModelHistory(workspace),
        get_tracer(load_settings()),
        RegistryAdmission(load_settings(), settings.global_slots),
        before_request,
    )


def build_predictor(
    workspace: Workspace, before_request: Callable[[], None] | None = None
) -> Predictor:
    return Predictor(
        ConversationStore(workspace), build_llm(workspace, before_request), ModelSettings()
    )


def build_handler(
    workspace: Workspace, versions: VersionSource | None = None
) -> Callable[[RunScope, dict], None]:
    return Extractor(
        versions or LocalVersions(workspace),
        build_predictor(workspace),
        get_tracer(load_settings()),
    ).run


def build_router(workspace: Workspace, db: PostgresConnections) -> APIRouter:
    return usage_router(Usage(ModelHistory(workspace)))
