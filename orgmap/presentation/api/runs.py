"""Tier: Presentation · Submit run work asynchronously and expose scoped progress."""

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, Query, Response, status

from orgmap.presentation.api.auth import KeyScopeDep, OrganizationDep, PipelineDep, RunDep
from orgmap.shared.constants import TEST_SCHEMA, ApiDefaults, QueueDefaults
from orgmap.shared.models.jobs import (
    CreatedRun,
    Enqueued,
    JobStatus,
    NewRun,
    OrganizationLabel,
    RunPage,
    RunStatus,
)
from orgmap.shared.types import Environment

router = APIRouter()


@router.get("/health")
def health(pipeline: PipelineDep) -> dict[str, str]:
    """Require registry read access, without exposing individual organization routes."""
    if not pipeline.health():
        raise HTTPException(status_code=503, detail="Registry unavailable")
    return {"status": "ok", "registry": "ok"}


@router.get("/organization")
def current_organization(
    scope: KeyScopeDep, pipeline: PipelineDep, env: Environment = TEST_SCHEMA
) -> OrganizationLabel:
    """Return only the label belonging to this credential."""
    if scope.env != env:
        raise HTTPException(403, "Scope denied")
    return pipeline.label(scope)


@router.get("/{organization_id}/runs")
def history(
    scope: OrganizationDep,
    pipeline: PipelineDep,
    cursor: UUID | None = None,
    status: str | None = None,
    prefix: Annotated[str, Query(pattern="^[0-9A-Fa-f-]{0,36}$")] = "",
    limit: Annotated[int, Query(ge=1, le=ApiDefaults.MAX_RUN_PAGE)] = ApiDefaults.RUN_PAGE,
) -> RunPage:
    return pipeline.history(scope, cursor, status, prefix, limit)


@router.get("/jobs/{job_id}")
def job(
    job_id: UUID, scope: KeyScopeDep, pipeline: PipelineDep, env: Environment | None = None
) -> JobStatus:
    if env is not None and scope.env != env:
        raise HTTPException(403, "Scope denied")
    record = pipeline.job(scope, job_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return record


@router.post(
    "/{organization_id}/runs",
    status_code=status.HTTP_202_ACCEPTED,
    responses={201: {"model": CreatedRun, "description": "Created without scheduling"}},
)
def create_run(
    request: NewRun,
    scope: OrganizationDep,
    pipeline: PipelineDep,
    response: Response,
    defer: bool = True,
) -> CreatedRun:
    if defer:
        response.status_code = status.HTTP_201_CREATED
    return pipeline.create(scope, request, defer)


@router.get("/{organization_id}/runs/{run_id}")
def read_run(scope: RunDep, pipeline: PipelineDep) -> RunStatus:
    return pipeline.read(scope)


@router.post("/{organization_id}/runs/{run_id}/stages/{stage}", status_code=202)
def enqueue_stage(
    stage: str,
    scope: RunDep,
    pipeline: PipelineDep,
    work_key: Annotated[
        str | None,
        Header(alias="Idempotency-Key", min_length=1, max_length=QueueDefaults.MAX_WORK_KEY),
    ] = None,
    payload: dict[str, Any] | None = None,
) -> Enqueued:
    return pipeline.enqueue(scope, stage, payload or {}, work_key)
