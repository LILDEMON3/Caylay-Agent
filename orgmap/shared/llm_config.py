"""Tier: Cross-cutting · Read role credentials only from the process environment."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from orgmap.shared.errors import ConfigurationError

Role = Literal["extractor", "checker", "researcher"]


class ModelEndpoint(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    model: str = Field(pattern=r"\S")
    base_url: str
    api_key: SecretStr = Field(min_length=1, repr=False, exclude=True)
    input_per_million: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    output_per_million: float | None = Field(default=None, ge=0, allow_inf_nan=False)

    @field_validator("base_url")
    @classmethod
    def validate_endpoint(cls, value: str) -> str:
        parsed = HttpUrl(value)
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("Use a model URL without credentials, query or fragment")
        return value


class ModelSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="ORGMAP_LLM__", env_nested_delimiter="__", hide_input_in_errors=True
    )

    extractor: ModelEndpoint | None = None
    checker: ModelEndpoint | None = None
    researcher: ModelEndpoint | None = None
    timeout_s: float = Field(default=120, gt=0, allow_inf_nan=False)
    attempts: int = Field(default=3, ge=1, le=10)
    backoff_s: float = Field(default=1, gt=0, allow_inf_nan=False)
    parallelism: int = Field(default=4, ge=1, le=256)
    input_cap: int = Field(default=80000, gt=0)
    overlap: int = Field(default=2, ge=0)
    fuzzy_threshold: float = Field(default=90, gt=0, le=100)
    source_thresholds: dict[str, float] = Field(default_factory=dict)
    contact_limit: int = Field(default=10, gt=0)
    nearby_hours: int = Field(default=48, gt=0)
    name_similarity: float = Field(default=0.6, gt=0, le=1)

    @field_validator("source_thresholds")
    @classmethod
    def valid_thresholds(cls, values: dict[str, float]) -> dict[str, float]:
        if any(not 0 < value <= 100 for value in values.values()):
            raise ValueError("Fuzzy thresholds must be in (0,100]")
        return values

    def require(self, role: Role) -> ModelEndpoint:
        endpoint: ModelEndpoint | None = getattr(self, role)
        if endpoint is None:
            raise ConfigurationError(
                f"Configure ORGMAP_LLM__{role.upper()}__MODEL, BASE_URL, API_KEY"
            )
        return endpoint
