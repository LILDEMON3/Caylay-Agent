"""Tier: Composition · Reuse one version policy in API, extraction and research."""

from fastapi import APIRouter

from orgmap.bl.feedback.service import Feedback, ReviewSettings, VersionService
from orgmap.dal.interfaces.workspace import Workspace
from orgmap.dal.repositories.postgres.connections import PostgresConnections
from orgmap.dal.repositories.postgres.feedback import PostgresReviews, PostgresVersions
from orgmap.dal.repositories.postgres.results import PostgresResults
from orgmap.presentation.api.feedback import review_router, version_router


def build_versions(db: PostgresConnections) -> VersionService:
    return VersionService(PostgresVersions(db), ReviewSettings())


def build_feedback(db: PostgresConnections) -> Feedback:
    return Feedback(PostgresReviews(db), PostgresResults(db), ReviewSettings())


def build_router(workspace: Workspace, db: PostgresConnections) -> APIRouter:
    api = APIRouter()
    api.include_router(review_router(build_feedback(db)))
    api.include_router(version_router(build_versions(db)))
    return api
