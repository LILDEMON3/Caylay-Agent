"""Tier: Cross-cutting · Record budgets, split identities and the human approval gate."""

from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

from orgmap.shared.models.feedback import RatedFact
from orgmap.shared.models.scope import RunScope


class Optimize(BaseModel):
    model_config = ConfigDict(extra="forbid")
    run_id: UUID
    additional_runs: list[UUID] = []
    kind: Literal["prompt", "skill"]
    name: str = Field(pattern=r"^[a-z][a-z0-9_-]*$")
    max_calls: int = Field(gt=0)
    seconds: int = Field(gt=0)
    seed: int = 0


class Submitted(BaseModel):
    opt_id: UUID
    job_id: UUID


class Outcome(BaseModel):
    accuracy: float
    calibration: float | None
    quote_validity: float
    examples: int


class Optimization(BaseModel):
    opt_id: UUID = Field(default_factory=uuid4)
    request: Optimize
    calls: int = 0
    elapsed_s: float = 0
    source_id: UUID
    baseline_id: UUID
    candidate_id: UUID | None = None
    train: list[str] = []
    held_out: list[str] = []
    scores: dict[str, Outcome] = {}
    decision: Literal["queued", "running", "eligible", "rejected", "failed"] = "queued"
    reason: str | None = None


class Example(BaseModel):
    scope: RunScope
    fact: RatedFact
    conversation_id: str
    people: set[str]
    feedback: list[str]


class Prediction(BaseModel):
    value: str | None = None
    confidence: Literal["high", "medium", "low"] | None = None
    valid: bool = False
    note: str = ""


class Proposal(BaseModel):
    body: str = Field(pattern=r"\S")


class PurposeCheck(BaseModel):
    preserved: bool
