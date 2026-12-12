"""Tier: Cross-cutting · Load process settings explicitly so imports need no environment."""

from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict, SettingsError

from orgmap.shared import constants
from orgmap.shared.errors import ConfigurationError
from orgmap.shared.jobs import QueueSettings
from orgmap.shared.tracing import TraceSettings
from orgmap.shared.types import LogLevel


class StoreSettings(BaseModel):
    """Validate store names here and resolve provider names after registration."""

    model_config = ConfigDict(
        frozen=True, extra="forbid", str_strip_whitespace=True, str_min_length=1
    )

    raw_payloads: str = constants.POSTGRES
    conversations: str = constants.POSTGRES
    segments: str = constants.POSTGRES
    edges: str = constants.DUCKDB
    claims: str = constants.POSTGRES
    queue: str = constants.POSTGRES
    board: str = constants.POSTGRES
    versions: str = constants.POSTGRES
    ratings: str = constants.POSTGRES
    audit: str = constants.POSTGRES


class Settings(BaseSettings):
    """Keep deployment settings immutable while requests select their own run scope."""

    model_config = SettingsConfigDict(
        env_prefix=constants.ENV_PREFIX,
        env_nested_delimiter=constants.ENV_DELIMITER,
        env_file=constants.ENV_FILE,
        env_file_encoding=constants.ENV_ENCODING,
        dotenv_filtering=constants.DOTENV_FILTER,
        frozen=True,
        validate_default=True,
        extra="forbid",
        hide_input_in_errors=True,
    )

    stores: StoreSettings = Field(default_factory=StoreSettings)
    worker: QueueSettings = Field(default_factory=QueueSettings)
    workspace_root: Path = Path(constants.WorkspaceDefaults.ROOT)
    workspace_threads: int = Field(default=constants.WorkspaceDefaults.THREADS, gt=0)
    workspace_memory_mb: int = Field(default=constants.WorkspaceDefaults.MEMORY_MB, gt=0)
    workspace_lock_wait_s: int = Field(default=constants.WorkspaceDefaults.LOCK_WAIT_S, gt=0)
    workspace_ttl_s: int = Field(default=constants.WorkspaceDefaults.TTL_SECONDS, gt=0)
    recovery_ttl_s: int = Field(default=constants.WorkspaceDefaults.RECOVERY_SECONDS, gt=0)
    api_keys_file: Path = Path(constants.ApiDefaults.KEYS_FILE)
    tracing: TraceSettings = Field(default_factory=TraceSettings)
    pool_size: int = Field(default=constants.DEFAULT_POOL_SIZE, gt=0)
    pool_max_overflow: int = Field(default=constants.DEFAULT_POOL_MAX_OVERFLOW, ge=0)
    pool_pre_ping: bool = constants.DEFAULT_POOL_PRE_PING
    pool_timeout_s: int = Field(default=constants.DEFAULT_POOL_TIMEOUT_S, gt=0)
    connect_timeout_s: int = Field(
        default=constants.DEFAULT_CONNECT_TIMEOUT_S, ge=constants.MIN_CONNECT_TIMEOUT_S
    )
    registry_host: str = constants.DEFAULT_HOST
    registry_port: int = Field(
        default=constants.DEFAULT_PORT, ge=constants.MIN_PORT, le=constants.MAX_PORT
    )
    registry_database: str = constants.DEFAULT_REGISTRY_DATABASE
    registry_user: str = constants.DEFAULT_REGISTRY_USER
    registry_password: SecretStr | None = Field(default=None, exclude=True, repr=False)
    log_level: LogLevel = constants.DEFAULT_LOG_LEVEL
    log_transcripts: bool = constants.DEFAULT_LOG_TRANSCRIPTS

    @field_validator("registry_host", "registry_database", "registry_user")
    @classmethod
    def validate_registry_name(cls, value: str) -> str:
        """Trim connection names separately because spaces can be valid in passwords."""
        if not value.strip():
            raise ValueError("must contain a non-whitespace character")
        return value.strip()


def load_settings() -> Settings:
    """Report all invalid settings together without logging raw validation inputs."""
    try:
        return Settings()
    except SettingsError:
        raise ConfigurationError("Cannot parse settings. Check ORGMAP_STORES JSON.") from None
    except ValidationError as exc:
        issues = []
        for error in exc.errors(include_input=False, include_url=False, include_context=False):
            field = constants.ENV_DELIMITER.join(map(str, error["loc"]))
            name = f"{constants.ENV_PREFIX}{field.upper()}" if field else "settings"
            issues.append(f"{name} ({error['msg']})")
        raise ConfigurationError("Invalid settings: " + ", ".join(issues)) from None


class MigrationCredentials(BaseSettings):
    """Only the operator command loads this file. Never fall back to the API login."""

    model_config = SettingsConfigDict(
        env_prefix=constants.MIGRATOR_ENV_PREFIX,
        env_file=constants.MIGRATOR_ENV_FILE,
        env_file_encoding=constants.ENV_ENCODING,
        hide_input_in_errors=True,
        frozen=True,
    )

    user: str = Field(pattern=constants.NON_WHITESPACE)
    password: SecretStr = Field(min_length=1, exclude=True, repr=False)


class OrganizationMigrationCredentials(MigrationCredentials):
    """Supply the target's credentials per invocation, away from the registry login."""

    model_config = SettingsConfigDict(env_prefix=constants.ORG_MIGRATOR_PREFIX, env_file=None)
