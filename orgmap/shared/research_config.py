"""Tier: Shared · Run-pinned policies put expensive or subjective choices under operator control."""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from orgmap.shared import inference_constants as limits
from orgmap.shared.constants import ENV_FILE


class ResearchPolicy(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="ORGMAP_RESEARCH_", env_file=ENV_FILE, extra="ignore"
    )
    boundary: int = Field(default=3, ge=1)
    lease_seconds: int = Field(default=1800, gt=0)
    fuzzy: float = Field(default=90, gt=0, le=100)
    trigram: float = Field(default=0.65, gt=0, le=1)
    contest_margin: float = Field(default=0.2, ge=0, le=1)
    rebuttal_threshold: float = Field(default=0.8, gt=0, le=1)
    similarity_threshold: float = Field(default=0.9, gt=0, le=1)
    argument_weight: float = Field(default=1, gt=0)
    pair_weight: float = Field(default=1, gt=0)
    sql_timeout: float = Field(default=15, gt=0, le=60)


class AgentPolicy(ResearchPolicy):
    max_depth: int = Field(default=limits.MAX_DEPTH, ge=0, le=limits.DEPTH_CEILING)
    max_investigators: int = Field(default=limits.MAX_INVESTIGATORS, ge=1, le=64)
    parallel_investigators: int = Field(default=limits.PARALLEL_INVESTIGATORS, ge=1, le=16)
    workers: int = Field(default=2, ge=1, le=32)
    recursion_limit: int = Field(default=80, ge=5, le=500)
    max_attempts: int = Field(default=3, ge=1, le=10)
    agent_calls: int = Field(default=40, ge=1)
    run_calls: int = Field(default=30000, ge=1)
    agent_tokens: int = Field(default=120000, ge=1)
    run_tokens: int = Field(default=20000000, ge=1)
    agent_seconds: int = Field(default=900, ge=1)
    run_seconds: int = Field(default=43200, ge=1)
    max_rounds: int = Field(default=3, ge=0)
    max_new_per_round: int = Field(default=50, ge=1)
    max_total_accounts: int = Field(default=300, ge=1)
    approval: bool = True
    approve_merges: bool = True
    allowlists: dict[str, list[str]] = Field(default_factory=dict)
