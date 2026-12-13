"""Tier: Cross-cutting · Candidate search limits affect signal recall, never identity decisions."""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class EntitySettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ORGMAP_ENTITIES__")

    contact_limit: int = Field(default=10, gt=0)
    nearby_hours: int = Field(default=48, gt=0)
    name_similarity: float = Field(default=0.6, gt=0, le=1)
    splink_cleanup: bool = False
    spelling_similarity: float = Field(default=0.94, gt=0, le=1)
