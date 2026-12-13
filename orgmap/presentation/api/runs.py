"""Tier: Presentation · Submit run work asynchronously and expose scoped progress."""

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, Response, status

from orgmap.presentation.api.auth import KeyScopeDep, OrganizationDep, PipelineDep, RunDep
from orgmap.shared.constants import QueueDefaults
from orgmap.shared.models.jobs import CreatedRun, Enqueued, JobStatus, NewRun, RunStatus

router = APIRouter()


@router.get("/health")
def health(pipeline: PipelineDep) -> dict[str, str]:
    """Require registry read access, without exposing individual organization routes."""
    if not pipeline.health():
        raise HTTPException(status_code=503, detail="Registry unavailable")
    return {"status": "ok", "registry": "ok"}


@router.get("/jobs/{job_id}")
def job(job_id: UUID, scope: KeyScopeDep, pipeline: PipelineDep) -> JobStatus:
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
    defer: bool = False,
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
