"""Tier: Presentation · Derive organization and run scopes from verified credentials."""

from hashlib import sha256
from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, Request
from fastapi.security import APIKeyHeader

from orgmap.bl.pipeline.service import PipelineService
from orgmap.shared.auth import ApiKeys, Grant
from orgmap.shared.constants import TEST_SCHEMA, ApiDefaults
from orgmap.shared.models.scope import OrganizationScope, RunScope
from orgmap.shared.types import Environment

header = APIKeyHeader(name=ApiDefaults.KEY_HEADER, auto_error=False)


def service(request: Request) -> PipelineService:
    return request.app.state.pipeline


PipelineDep = Annotated[PipelineService, Depends(service)]


def grant(request: Request, raw_key: Annotated[str | None, Depends(header)]) -> Grant:
    keys: ApiKeys = request.app.state.keys
    entry = keys.authenticate(raw_key) if raw_key else None
    if entry is None:
        raise HTTPException(status_code=401, detail="Valid API key required")
    return entry


GrantDep = Annotated[Grant, Depends(grant)]


def client_id(key: GrantDep) -> str:
    """Avoid exposing a credential digest as a business identifier."""
    return sha256(key.digest.encode()).hexdigest()


ClientDep = Annotated[str, Depends(client_id)]


def key_scope(key: GrantDep) -> OrganizationScope:
    return OrganizationScope(organization_id=key.organization_id, env=key.env)


KeyScopeDep = Annotated[OrganizationScope, Depends(key_scope)]


def organization(
    organization_id: str, scope: KeyScopeDep, pipeline: PipelineDep, env: Environment = TEST_SCHEMA
) -> OrganizationScope:
    if scope.organization_id != organization_id or scope.env != env:
        raise HTTPException(status_code=403, detail="Scope denied")
    pipeline.require_active(scope)
    return scope


OrganizationDep = Annotated[OrganizationScope, Depends(organization)]


def run(run_id: UUID, scope: OrganizationDep, pipeline: PipelineDep) -> RunScope:
    selected = RunScope(**scope.model_dump(), run_id=run_id)
    pipeline.require_run(selected)
    return selected


RunDep = Annotated[RunScope, Depends(run)]
