"""Tier: Cross-cutting · Each worker process explicitly serves one environment."""

from pydantic import BaseModel, ConfigDict, Field

from orgmap.shared.constants import TEST_SCHEMA
from orgmap.shared.constants import QueueDefaults as defaults
from orgmap.shared.types import Environment


class QueueSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    env: Environment = TEST_SCHEMA
    poll_s: float = Field(default=defaults.DEFAULT_POLL_S, gt=0, le=defaults.MAX_INTERVAL_S)
    lease_s: int = Field(default=defaults.DEFAULT_LEASE_S, gt=0, le=defaults.MAX_INTERVAL_S)
    max_attempts: int = Field(default=defaults.DEFAULT_ATTEMPTS, gt=0, le=defaults.MAX_ATTEMPTS)
    retry_base_s: int = Field(
        default=defaults.DEFAULT_RETRY_BASE_S, gt=0, le=defaults.MAX_INTERVAL_S
    )
    retry_cap_s: int = Field(default=defaults.DEFAULT_RETRY_CAP_S, gt=0, le=defaults.MAX_INTERVAL_S)
