"""Tier: Presentation · Inspect aggregate spend without exposing provider payloads."""

from fastapi import APIRouter

from orgmap.bl.extraction.service import Usage
from orgmap.presentation.api.scope import RunDep


def usage_router(service: Usage) -> APIRouter:
    router = APIRouter()

    @router.get("/{organization_id}/runs/{run_id}/llm-usage", tags=["Extraction"])
    def llm_usage(scope: RunDep) -> list[dict]:
        return service.report(scope)

    return router
