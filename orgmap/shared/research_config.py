"""Tier: Shared · Run-pinned policies put expensive or subjective choices under operator control."""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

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
