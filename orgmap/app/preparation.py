"""Tier: Composition root · Use the same prepared data in the worker and HTTP reader."""

from collections.abc import Callable

from fastapi import APIRouter

from orgmap.bl.preparation.service import PreparationService
from orgmap.dal.interfaces.workspace import Workspace
from orgmap.dal.repositories.duckdb.preparation.store import DuckPreparation
from orgmap.presentation.api.preparation import router
from orgmap.shared.models.scope import RunScope


def build_service(workspace: Workspace) -> PreparationService:
    return PreparationService(DuckPreparation(workspace))


def build_handler(workspace: Workspace) -> Callable[[RunScope, dict], None]:
    return build_service(workspace).prepare


def build_router(workspace: Workspace) -> APIRouter:
    return router(build_service(workspace))
