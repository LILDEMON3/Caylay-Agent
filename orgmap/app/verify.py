"""Tier: Composition root · Wire the independent checker and run-local verification results."""

from collections.abc import Callable

from fastapi import APIRouter

from orgmap.app.extract import build_llm
from orgmap.bl.verification.service import Checker, Verification
from orgmap.dal.interfaces.workspace import Workspace
from orgmap.dal.repositories.duckdb.verification.store import Grades
from orgmap.dal.repositories.postgres.connections import PostgresConnections
from orgmap.presentation.api.verification import metrics_router
from orgmap.shared.llm_config import ModelSettings
from orgmap.shared.models.scope import RunScope


def build_checker(workspace: Workspace) -> Checker:
    return Checker(build_llm(workspace))


def build_reports(workspace: Workspace) -> Verification:
    return Verification(Grades(workspace), build_checker(workspace), ModelSettings())


def build_handler(workspace: Workspace) -> Callable[[RunScope, dict], None]:
    return build_reports(workspace).run


def build_router(workspace: Workspace, db: PostgresConnections) -> APIRouter:
    return metrics_router(build_reports(workspace))
