"""Tier: Cross-cutting · Keep review evidence, version ancestry and scores explicit."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from orgmap.shared.constants import NON_WHITESPACE
from orgmap.shared.models.results import Confidence

type VersionKind = Literal["prompt", "skill", "config", "catalog"]
type RequiredText = Annotated[str, Field(pattern=NON_WHITESPACE)]


class Draft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: VersionKind
    name: str = Field(pattern=r"^[a-z][a-z0-9_-]*$")
    body: RequiredText
    purpose: RequiredText


class Version(Draft):
    active: bool = False
    version_id: UUID = Field(default_factory=uuid4)
    parent_id: UUID | None = None
    base_id: UUID | None = None
    diff: str
    created_by: Literal["human", "gepa", "library", "builtin"]
    status: Literal["draft", "test", "prod", "retired"] = "draft"
    metrics: dict[str, JsonValue] = {}
    created_at: datetime | None = None


class LibraryItem(Draft):
    base_id: UUID


class Approval(BaseModel):
    expected_name: str | None = None
    expected_active: UUID | None


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid")
    snapshot_id: UUID
    target_type: Literal["node", "missing_person", "edge", "quote", "verdict"]
    target_id: RequiredText
    label: RequiredText
    comment: str = ""


class RatedFact(BaseModel):
    person_id: str
    question: str
    value: str | None
    correct: bool
    confidence: Confidence | None
    msg_id: str | None = None
    quote: str | None = None
    comment: str = ""


class Rating(Review):
    rater: RequiredText
    rating_id: UUID = Field(default_factory=uuid4)
    run_id: UUID
    facts: list[RatedFact]
    created_at: datetime | None = None


class Score(BaseModel):
    accuracy: float | None
    membership_accuracy: float | None
    manager_precision: float | None
    manager_recall: float | None
    department_accuracy: float | None
    quote_support: float | None
    unresolved_rate: float | None
    calibration: float | None
    calibration_target: float
    counts: dict[str, int]


class Agreement(BaseModel):
    paired_nodes: int
    pairs: int
    agreement: float | None
