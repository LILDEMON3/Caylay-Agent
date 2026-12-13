"""Tier: Cross-cutting · Separate public run information from private worker tokens."""

from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from orgmap.shared.constants import NON_WHITESPACE, QueueDefaults
from orgmap.shared.models.ingestion import Source
from orgmap.shared.models.scope import RunScope


class NewRun(BaseModel):
    model_config = ConfigDict(extra="forbid")

    seeds: list[Annotated[str, Field(pattern=NON_WHITESPACE)]] = Field(min_length=1)
    versions: dict[str, Any] = Field(default_factory=dict)
    params: dict[str, Any] = Field(default_factory=dict)

    @field_validator("params")
    @classmethod
    def reject_preauthorization(cls, params: dict[str, Any]) -> dict[str, Any]:
        if {"research_decision", "research_thread"} & params.keys():
            raise ValueError("Research approvals require a paused job")
        return params


class RunSubmission(NewRun):
    """Source references travel with the initial job so retries can rebind them."""

    sources: list[Source] = Field(default_factory=list)


class NamedSubmission(RunSubmission):
    organization_name: str = Field(pattern=NON_WHITESPACE)
    sources: list[Source] = Field(min_length=1)


class JobRequest(BaseModel):
    kind: str = Field(pattern=NON_WHITESPACE)
    work_key: str = Field(min_length=1, max_length=QueueDefaults.MAX_WORK_KEY)
    payload: dict[str, Any]
    max_attempts: int = Field(ge=1, le=QueueDefaults.MAX_ATTEMPTS)


class CreatedRun(BaseModel):
    run_id: UUID
    job_id: UUID | None


class StartedRun(RunScope):
    job_id: UUID


class Enqueued(BaseModel):
    run_id: UUID
    job_id: UUID


class JobStatus(Enqueued):
    kind: str
    status: str
    attempts: int
    max_attempts: int
    run_after: datetime
    created_at: datetime
    updated_at: datetime
    finished_at: datetime | None
    error_code: str | None
    trace_id: str | None


class StageProgress(BaseModel):
    job_id: UUID
    stage: str
    status: str
    attempt: int
    updated_at: datetime


class RunStatus(NewRun):
    run_id: UUID
    status: str
    created_at: datetime
    finished_at: datetime | None
    jobs: list[JobStatus]
    stages: list[StageProgress]


class JobLease(BaseModel):
    model_config = ConfigDict(frozen=True)

    scope: RunScope
    job_id: UUID
    lease_token: UUID = Field(repr=False)
    kind: str
    attempts: int
    max_attempts: int
    payload: dict[str, Any] = Field(repr=False)


class OrganizationLabel(BaseModel):
    organization_id: str
    name: str


class RunSummary(BaseModel):
    run_id: UUID
    created_at: datetime
    finished_at: datetime | None
    status: str
    seed_count: int


class RunPage(BaseModel):
    items: list[RunSummary]
    next_cursor: UUID | None
