"""Tier: Cross-cutting · Validate adapter inputs before a page can advance its cursor."""

from datetime import datetime
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    SecretStr,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict

from orgmap.shared import ingestion_constants as defaults
from orgmap.shared.constants import NON_WHITESPACE

type Identifier = Annotated[str, Field(pattern=NON_WHITESPACE)]
type Reference = Annotated[str, Field(pattern=defaults.REFERENCE)]


class Source(BaseModel):
    """A run binds one resource per kind. Only operators can supply addresses or credentials."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    source_id: Reference
    kind: Literal["communication", "transcript"]
    adapter: Reference
    resource: Reference
    normaliser: Reference = "auto"


class HttpResource(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    url: str = Field(pattern=r"^https://[^\s]+$")
    bearer: SecretStr | None = None


class IngestionSettings(BaseSettings):
    """Secrets live only in deployment settings, partitioned by organization and environment."""

    model_config = SettingsConfigDict(
        env_prefix=defaults.ENV_PREFIX, frozen=True, hide_input_in_errors=True
    )
    root: Path | None = None
    http: dict[str, dict[str, dict[str, dict[str, HttpResource]]]] = Field(
        default_factory=dict, exclude=True, repr=False
    )
    requests_per_second: float = Field(default=defaults.REQUEST_RATE, gt=0, allow_inf_nan=False)
    timeout_s: float = Field(default=defaults.REQUEST_TIMEOUT, gt=0, allow_inf_nan=False)
    attempts: int = Field(default=defaults.ATTEMPTS, gt=0)
    max_backoff_s: float = Field(default=defaults.MAX_BACKOFF, gt=0, allow_inf_nan=False)
    max_response_bytes: int = Field(default=defaults.MAX_RESPONSE_BYTES, gt=0)
    page_size: int = Field(default=defaults.PAGE_SIZE, gt=0, le=defaults.MAX_PAGE_SIZE)


class SyncPlan(BaseModel):
    """A fresh sync key starts a new pass. Retries keep the original key."""

    seeds: list[Identifier] = Field(min_length=1)
    expansion: list[Identifier] = Field(default_factory=list)
    round: int = Field(default=0, ge=0)
    sync_key: Reference = "initial"
    batch_size: int = Field(default=defaults.BATCH_SIZE, ge=1)
    max_endpoint_users: int = Field(default=defaults.MAX_ENDPOINT_USERS, ge=1)
    window_start: AwareDatetime | None = None
    window_end: AwareDatetime | None = None
    fetch_policy: Reference = "full"

    @model_validator(mode="after")
    def check_bounds(self) -> Self:
        if self.window_start and self.window_end and self.window_end <= self.window_start:
            raise ValueError("window_end must be after window_start")
        if bool(self.round) != bool(self.expansion):
            raise ValueError("Expansion requires both a positive round and accounts")
        return self


class Communication(BaseModel):
    conversation_id: Identifier
    account_a: Identifier
    account_b: Identifier
    endpoint_a: Identifier | None = None
    endpoint_b: Identifier | None = None
    direction: Literal["incoming", "outgoing"]
    started_at: AwareDatetime
    ended_at: AwareDatetime

    @model_validator(mode="after")
    def validate_interval(self) -> Self:
        if self.ended_at < self.started_at:
            raise ValueError("Conversation ends before it starts")
        return self


class Page(BaseModel):
    rows: list[Communication]
    next_cursor: str | None = None
    body: str
    watermark: str | None = None


class Transcript(BaseModel):
    conversation_id: Identifier
    content: JsonValue
    body: str
    next_cursor: str | None = None


class Segment(BaseModel):
    msg_id: str
    conversation_id: str
    segment_index: int = Field(ge=0)
    speaker_side: Literal["a", "b", "unknown"]
    speaker_account: str | None
    start_offset_s: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    text: str


class Conversation(BaseModel):
    conversation_id: str
    account_a: str
    account_b: str
    endpoint_a: str | None
    endpoint_b: str | None
    starter_account: str | None
    started_at: datetime
    ended_at: datetime
    duration_s: float
    transcript_status: str


class Account(BaseModel):
    account_id: str
    observation: Literal["full", "partial"]
    first_queried_batch: str | None


class Batch(BaseModel):
    batch_id: str
    round: int
    account_ids: list[str]
    requested_at: datetime
    status: str
    n_rows: int


class Checkpoint(BaseModel):
    source_id: str
    scope: str
    cursor: str | None = None
    last_success_at: datetime | None = None
    error: str | None = None
    done: bool = False


class Progress(BaseModel):
    counts: dict[str, int]
    checkpoints: list[Checkpoint]
