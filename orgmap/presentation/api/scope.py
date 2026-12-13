"""Tier: Presentation · Select a registered route behind an access-controlled gateway."""

from typing import Annotated
from uuid import UUID

from fastapi import Depends, Header, HTTPException, Request

from orgmap.bl.pipeline.service import PipelineService
from orgmap.shared.constants import TEST_SCHEMA, ApiDefaults
from orgmap.shared.models.scope import OrganizationScope, RunScope
from orgmap.shared.types import Environment


def service(request: Request) -> PipelineService:
    return request.app.state.pipeline


PipelineDep = Annotated[PipelineService, Depends(service)]


def client_id(
    actor: Annotated[
        str | None, Header(alias=ApiDefaults.ACTOR_HEADER, max_length=ApiDefaults.MAX_ACTOR_LENGTH)
    ] = None,
) -> str:
    """Attribution only. Infrastructure must replace caller-supplied identity headers."""
    return (actor or "").strip() or ApiDefaults.ANONYMOUS


ClientDep = Annotated[str, Depends(client_id)]


def environment(request: Request, env: Environment | None = None) -> Environment:
    pinned: Environment | None = request.app.state.api_env
    if len(request.query_params.getlist("env")) > 1:
        raise HTTPException(422, "Select a single environment")
    if pinned and env and pinned != env:
        raise HTTPException(403, "Environment does not match this API deployment")
    return pinned or env or TEST_SCHEMA


EnvironmentDep = Annotated[Environment, Depends(environment)]


def organization(
    organization_id: str, pipeline: PipelineDep, env: EnvironmentDep
) -> OrganizationScope:
    scope = OrganizationScope(organization_id=organization_id, env=env)
    pipeline.require_active(scope)
    return scope


OrganizationDep = Annotated[OrganizationScope, Depends(organization)]


def run(run_id: UUID, scope: OrganizationDep, pipeline: PipelineDep) -> RunScope:
    selected = RunScope(**scope.model_dump(), run_id=run_id)
    pipeline.require_run(selected)
    return selected


RunDep = Annotated[RunScope, Depends(run)]
