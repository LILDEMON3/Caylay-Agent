"""Tier: Cross-cutting · Keep graph evidence scoped, reproducible and separate from verdicts."""

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from orgmap.shared import graph_constants as c
from orgmap.shared.constants import ENV_FILE
from orgmap.shared.models.edge import Edge

Layer = Literal["comms", "starter", "endpoints", "acts", "computers", "combined"]
Month = Annotated[str, Field(pattern=c.MONTH_PATTERN)]
Weight = Annotated[FiniteFloat, Field(ge=0)]
Positive = Annotated[FiniteFloat, Field(gt=0)]


class GraphSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ORGMAP_GRAPH_", env_file=ENV_FILE, extra="ignore")
    memory_mib: int = Field(default=c.DEFAULT_MEMORY_MIB, gt=0)
    small_graph: int = Field(default=c.DEFAULT_SMALL_GRAPH, gt=0)
    min_conversations: int = Field(default=c.DEFAULT_MIN_CONVERSATIONS, ge=1)
    random_seed: int = Field(default=c.DEFAULT_GRAPH_SEED, ge=0, lt=2**31)
    accepted_weight: float = Field(default=c.DEFAULT_ACCEPTED_WEIGHT, gt=0, lt=1)
    damping: float = Field(default=c.DEFAULT_DAMPING, gt=0, lt=1)
    null_trials: int = Field(default=c.DEFAULT_NULL_TRIALS, gt=0)
    hits_iterations: int = Field(default=c.DEFAULT_HITS_ITERATIONS, gt=0)
    hits_tolerance: Positive = c.DEFAULT_HITS_TOLERANCE
    sample: int = Field(default=c.DEFAULT_SAMPLE, gt=0)
    regularization: Positive = c.DEFAULT_REGULARIZATION
    work_start: int = Field(default=c.DEFAULT_WORK_START, ge=0, le=23)
    work_end: int = Field(default=c.DEFAULT_WORK_END, ge=1, le=24)
    wide_span: int = Field(default=c.DEFAULT_WIDE_SPAN, gt=0)
    deep_tree: int = Field(default=c.DEFAULT_DEEP_TREE, gt=0)
    high_rank_fraction: float = Field(default=c.DEFAULT_HIGH_RANK_FRACTION, gt=0, lt=1)
    weak_group_size: int = Field(default=c.DEFAULT_WEAK_GROUP_SIZE, gt=0)
    significance: float = Field(default=c.DEFAULT_SIGNIFICANCE, gt=0, lt=1)

    @model_validator(mode="after")
    def check_hours(self) -> Self:
        if self.work_start >= self.work_end:
            raise ValueError("Choose an increasing UTC work interval")
        return self


class GraphModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_min_length=1)


class ManagerEdge(GraphModel):
    manager: str
    report: str
    weight: FiniteFloat


class GraphQuery(GraphModel):
    tool: str
    account: str | None = None
    other: str | None = None
    layer: Layer | None = None
    seeds: list[str] | None = Field(default=None, min_length=1)
    accepted: list[str] = []
    radius: int | None = Field(default=None, ge=1, le=c.MAX_RADIUS)
    top_n: int = Field(default=c.DEFAULT_TOP_N, ge=1, le=c.MAX_TOP_N)
    month: Month | None = None
    months: list[Month] = Field(default=[], max_length=c.MAX_MONTHS)
    metric: str | None = None
    resolution: Positive = c.DEFAULT_RESOLUTION
    resolutions: list[Positive] = Field(
        default=list(c.DEFAULT_RESOLUTIONS), min_length=1, max_length=c.MAX_RESOLUTIONS
    )
    runs: int = Field(default=c.DEFAULT_REPETITIONS, gt=0, le=c.MAX_REPETITIONS)
    max_levels: int = Field(default=c.DEFAULT_LEVELS, ge=2)
    combination: dict[str, Weight] = c.DEFAULT_COMBINATION
    managers: list[ManagerEdge] = []
    units: dict[str, str] = {}
    root_threshold: FiniteFloat = c.DEFAULT_ROOT_WEIGHT


class GraphJob(GraphModel):
    queries: list[GraphQuery] = Field(default=[], max_length=c.MAX_REQUESTS)
    act_weights: dict[str, Weight] = {}
    act_version: str | None = None

    @model_validator(mode="after")
    def version_weights(self) -> Self:
        if bool(self.act_weights) != bool(self.act_version):
            raise ValueError("Supply act_version and act_weights together")
        return self


class Observation(GraphModel):
    observation: Literal["full", "partial"]
    first_queried_batch: str | None
    visible_share: float | None
    lower_bound: bool
    observed_conversations: int
    seed_conversations: int
    distinct_seeds: int
    observed_contacts: int
    in_scope_share: float | None


class Snapshot(GraphModel):
    revision: str
    act_version: str | None
    observations: dict[str, Observation]
    seeds: list[str]
    accepted: list[str] = []
    edges: list[Edge]
    edge_hash: str | None = None
    working_hours: int = 0
    pair_total: int = 0


class GraphResult(GraphModel):
    tool: str
    layer: str
    graph_hash: str
    parameters: dict
    observations: dict[str, Observation]
    rows: list[dict]
    details: dict = {}
