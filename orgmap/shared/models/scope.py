"""Tier: Cross-cutting · Keep routing context explicit across API and worker calls."""

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from orgmap.shared.constants import NON_WHITESPACE
from orgmap.shared.types import Environment


class OrganizationScope(BaseModel):
    """Require the caller to choose a schema before any organization operation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    organization_id: str = Field(pattern=NON_WHITESPACE)
    env: Environment


class RunScope(OrganizationScope):
    """Require a run identifier wherever concurrent runs must stay separate."""

    run_id: UUID
