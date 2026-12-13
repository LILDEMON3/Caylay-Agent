"""Tier: Composition · All model clients in a trial share a single run-scoped budget."""

from collections.abc import Callable
from typing import Any

from fastapi import APIRouter

from orgmap.app.extract import build_llm, build_predictor
from orgmap.app.feedback import build_feedback, build_versions
from orgmap.app.research import build_verdict
from orgmap.bl.optimization.dataset import Limits
from orgmap.bl.optimization.service import Optimizer, Providers, Trials
from orgmap.dal.interfaces.workspace import Workspace
from orgmap.dal.repositories.duckdb.examples import DuckExamples
from orgmap.dal.repositories.postgres.connections import PostgresConnections
from orgmap.dal.repositories.postgres.optimization import PostgresOptimization
from orgmap.presentation.api.optimization import router
from orgmap.shared.llm_config import ModelSettings
from orgmap.shared.models.scope import RunScope


def trials(db: PostgresConnections) -> Trials:
    return Trials(build_versions(db), PostgresOptimization(db), Limits())


def build_handler(
    workspace: Workspace, db: PostgresConnections
) -> Callable[[RunScope, dict[str, Any]], None]:
    providers = Providers(
        extractor=lambda charge: build_predictor(workspace, charge),
        verdict=lambda charge: build_verdict(workspace, db, charge),
        llm=lambda charge: build_llm(workspace, charge),
        model=lambda extractor: (
            ModelSettings().require("extractor" if extractor else "researcher").model
        ),
    )
    return Optimizer(trials(db), build_feedback(db), DuckExamples(workspace), providers).run


def build_router(workspace: Workspace, db: PostgresConnections) -> APIRouter:
    return router(trials(db))
