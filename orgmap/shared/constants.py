"""Tier: Cross-cutting · Collect application defaults and fixed policies in one place."""

from enum import StrEnum, auto
from types import MappingProxyType
from typing import Final

ENV_PREFIX: Final = "ORGMAP_"
ENV_DELIMITER: Final = "__"
ENV_FILE: Final = ".env"
ENV_ENCODING: Final = "utf-8"
DOTENV_FILTER: Final = "match_prefix"
NON_WHITESPACE: Final = r"\S"

DEFAULT_HOST: Final = "127.0.0.1"
DEFAULT_PORT: Final = 5432
MIN_PORT: Final = 1
MAX_PORT: Final = 65535
TEST_SCHEMA: Final = "test"
PROD_SCHEMA: Final = "prod"
REGISTRY_SCHEMA: Final = "public"
DEFAULT_REGISTRY_DATABASE: Final = "orgmap_registry"
DEFAULT_REGISTRY_USER: Final = "orgmap"

DEFAULT_LOG_LEVEL: Final = "INFO"
DEFAULT_LOG_TRANSCRIPTS: Final = False
LOG_CONTEXT_KEY: Final = "orgmap_context"
LOG_SCOPE_FIELDS: Final = frozenset({"organization_id", "env", "run_id"})
LOG_TIMESTAMP_FORMAT: Final = "iso"
TRANSCRIPT_FIELD: Final = "transcript"
DEBUG_METHOD: Final = "debug"
# New metadata needs explicit review before it can appear in container logs.
EVENT_FIELDS: Final = frozenset(
    {
        "event",
        "duration_ms",
        "outcome",
        "attempt",
        "error_type",
        "reason_code",
        "graph_hash",
        "params_hash",
        "tool",
    }
)

POSTGRES: Final = "postgres"
DUCKDB: Final = "duckdb"


class Capability(StrEnum):
    TRANSACTIONS = auto()
    ROW_LOCKING = auto()
    NOTIFICATIONS = auto()
    FULL_TEXT_SEARCH = auto()
    READ_ONLY_ROLES = auto()


# The board can poll when native notifications are unavailable.
REQUIRED_CAPABILITIES: Final = MappingProxyType(
    {
        "queue": frozenset({Capability.ROW_LOCKING, Capability.TRANSACTIONS}),
        "edges": frozenset({Capability.TRANSACTIONS}),
        "versions": frozenset({Capability.TRANSACTIONS}),
        "segments": frozenset({Capability.FULL_TEXT_SEARCH}),
    }
)

# Per process and per database login. Each replica has an independent pool.
DEFAULT_POOL_SIZE: Final = 3
DEFAULT_POOL_MAX_OVERFLOW: Final = 0
DEFAULT_POOL_PRE_PING: Final = True
DEFAULT_POOL_TIMEOUT_S: Final = 10
DEFAULT_CONNECT_TIMEOUT_S: Final = 5
MIN_CONNECT_TIMEOUT_S: Final = 2

MIGRATOR_ENV_FILE: Final = ".env.migrate"
MIGRATOR_ENV_PREFIX: Final = "ORGMAP_MIGRATOR_"
REGISTRY_TARGET: Final = "registry"
ORGANIZATION_TARGET: Final = "organization"
ORG_MIGRATOR_PREFIX: Final = "ORGMAP_ORGANIZATION_MIGRATOR_"
MIGRATION_ACTIONS: Final = ("current", "history", "heads", "revision", "upgrade", "downgrade")
DATABASE_ACTIONS: Final = frozenset({"current", "upgrade", "downgrade"})
DEFAULT_MIGRATION_ACTION: Final = "upgrade"


class OrganizationStatus(StrEnum):
    ACTIVE = auto()
    DISABLED = auto()


class OrganizationAction(StrEnum):
    REGISTER = auto()
    LIST = auto()
    ENABLE = auto()
    DISABLE = auto()
    CHECK = auto()


class QueueDefaults:
    """Bound polling, lease and retry policy for background jobs."""

    PIPELINE: Final = "pipeline"
    SOURCES_KEY: Final = "_initial_sources"
    STAGES_KEY: Final = "_pipeline_stages"
    MANUAL_STAGES: Final = frozenset({"optimize"})
    RENEWALS_PER_LEASE: Final = 3
    DEFAULT_POLL_S: Final = 2.0
    DEFAULT_LEASE_S: Final = 90
    DEFAULT_ATTEMPTS: Final = 4
    DEFAULT_RETRY_BASE_S: Final = 5
    DEFAULT_RETRY_CAP_S: Final = 300
    MAX_ATTEMPTS: Final = 32
    MAX_INTERVAL_S: Final = 86400
    MAX_WORK_KEY: Final = 128


class WorkspaceDefaults:
    """Budget each open run independently of the PostgreSQL pool size."""

    ROOT: Final = "./run-data"
    THREADS: Final = 2
    MEMORY_MB: Final = 512
    LOCK_WAIT_S: Final = 30
    EDGE_BATCH_SIZE: Final = 2048
    TTL_SECONDS: Final = 604800
    RECOVERY_SECONDS: Final = 2592000


class ApiDefaults:
    RUN_PAGE: Final = 30
    MAX_RUN_PAGE: Final = 100
    PREFIX: Final = "/api/v1"
    ACTOR_HEADER: Final = "X-Forwarded-User"
    ANONYMOUS: Final = "anonymous"
    MAX_ACTOR_LENGTH: Final = 256
    TITLE: Final = "Cornucopia"


class TraceDefaults:
    DISABLED: Final = "disabled"
    OPIK: Final = "opik"
    PROJECT: Final = "orgmap"
    ANALYTICS_ENV: Final = "OPIK_ANALYTICS_ENABLE"
    PAGE_SIZE: Final = 100


EVIDENCE_PAGE_SIZE = 50
EVIDENCE_SEARCH_LIMIT = 256
