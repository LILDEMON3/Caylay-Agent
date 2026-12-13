"""Tier: Presentation · Both trace endpoints require an authorized run."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query

from orgmap.bl.pipeline.service import Traces, TraceUnavailable
from orgmap.presentation.api.scope import RunDep
from orgmap.shared.models.scope import RunScope
from orgmap.shared.models.traces import TracePage

Page = Annotated[int, Query(ge=1)]


def router(service: Traces) -> APIRouter:
    api = APIRouter(tags=["Traces"])

    def read(scope: RunScope, page: int, trace_id: UUID | None = None) -> TracePage:
        try:
            result = service.read(scope, page, trace_id)
        except TraceUnavailable as exc:
            raise HTTPException(503, str(exc)) from exc
        if result is None:
            raise HTTPException(404, "Trace not found")
        return result

    @api.get("/{organization_id}/runs/{run_id}/traces")
    def history(scope: RunDep, page: Page = 1) -> TracePage:
        return read(scope, page)

    @api.get("/traces/{trace_id}")
    def detail(trace_id: UUID, scope: RunDep, page: Page = 1) -> TracePage:
        return read(scope, page, trace_id)

    return api
