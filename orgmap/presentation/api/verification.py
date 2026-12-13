"""Tier: Presentation · Expose aggregate rejection counts by source and program version."""

from fastapi import APIRouter

from orgmap.bl.verification.service import Verification
from orgmap.presentation.api.scope import RunDep


def metrics_router(service: Verification) -> APIRouter:
    router = APIRouter()

    @router.get("/{organization_id}/runs/{run_id}/verification/metrics", tags=["Verification"])
    def metrics(scope: RunDep) -> list[dict]:
        return service.metrics(scope)

    return router
