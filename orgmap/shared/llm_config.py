"""Tier: Cross-cutting · Read role credentials only from the process environment."""

from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    SecretStr,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict

from orgmap.shared import inference_constants as limits
from orgmap.shared.errors import ConfigurationError

Role = Literal["extractor", "checker", "researcher"]


class ContextPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    window: int = Field(default=limits.WINDOW_TOKENS, gt=0)
    target: int = Field(default=limits.TARGET_TOKENS, gt=0)
    output: int = Field(default=limits.OUTPUT_TOKENS, gt=0)
    report: int = Field(default=limits.REPORT_TOKENS, gt=0)
    delegate_at: float = Field(default=limits.DELEGATE_AT, gt=0, lt=1)
    compact_at: float = Field(default=limits.COMPACT_AT, gt=0, le=1)
    tokenizer: Literal["auto", "server", "bytes"] = "auto"
    tokenizer_path: str = Field(default="/tokenize", pattern=r"^/[A-Za-z0-9_/-]+$")

    @model_validator(mode="after")
    def valid(self) -> "ContextPolicy":
        if self.report > self.output or self.target + self.output > self.window:
            raise ValueError("Require report <= output and target + output <= window")
        if self.delegate_at >= self.compact_at:
            raise ValueError("Delegation must precede compaction")
        return self


class ModelEndpoint(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    model: str = Field(pattern=r"\S")
    base_url: str
    api_key: SecretStr = Field(min_length=1, repr=False, exclude=True)
    input_per_million: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    output_per_million: float | None = Field(default=None, ge=0, allow_inf_nan=False)

    @property
    def gemma(self) -> bool:
        return "gemma" in self.model.casefold()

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
    context: ContextPolicy = Field(default_factory=ContextPolicy)
    global_slots: int = Field(default=limits.GLOBAL_SLOTS, ge=1, le=256)
    provider_hints: bool | None = None
    timeout_s: float = Field(default=120, gt=0, allow_inf_nan=False)
    attempts: int = Field(default=3, ge=1, le=10)
    backoff_s: float = Field(default=1, gt=0, allow_inf_nan=False)
    parallelism: int = Field(default=4, ge=1, le=256)
    input_cap: int = Field(default=80000, gt=0)
    overlap: int = Field(default=2, ge=0)
    fuzzy_threshold: float = Field(default=90, gt=0, le=100)
    source_thresholds: dict[str, float] = Field(default_factory=dict)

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
