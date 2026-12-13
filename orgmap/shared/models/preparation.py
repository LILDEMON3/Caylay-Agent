"""Tier: Cross-cutting · Stage 2 · Separate extraction input from paged human reading."""

from datetime import date

from pydantic import AwareDatetime, BaseModel, Field

from orgmap.shared import preparation_constants as defaults
from orgmap.shared.models.ingestion import Identifier


class PreparationPlan(BaseModel):
    seeds: list[Identifier] = Field(min_length=1)
    expansion: list[Identifier] = Field(default_factory=list)
    round: int = Field(default=0, ge=0)
    expansion_weight: float = Field(default=defaults.EXPANSION_WEIGHT, gt=0, lt=1)
    cutoff_date: date | None = None
    min_duration_s: float = Field(default=0, ge=0, allow_inf_nan=False)
    skip_empty: bool = True
    noise: tuple[str, ...] = defaults.NOISE
    render_batch_size: int = Field(default=defaults.RENDER_BATCH, ge=1)


class QueueEntry(BaseModel):
    conversation_id: str
    pair_id: str
    position: int
    batch_date: date


class Metadata(BaseModel):
    conversation_id: str
    starter: str | None
    duration_s: float
    n_segments: int
    hour_of_day: int
    weekday: int
    eligible: bool
    pair_id: str
    n_eligible: int


class Rendered(QueueEntry):
    rendered: str
    tags: dict[str, str]


class PairRequest(BaseModel):
    account_a: Identifier
    account_b: Identifier
    offset: int = Field(default=0, ge=0)
    token_cap: int = Field(default=defaults.PAIR_BUDGET, ge=4, le=defaults.MAX_PAIR_BUDGET)
    window_start: AwareDatetime | None = None
    window_end: AwareDatetime | None = None


class PairPage(BaseModel):
    text: str
    next_offset: int | None
