"""Tier: Cross-cutting · Set conservative defaults for bounded source reads."""

from typing import Final

BATCH_SIZE: Final = 50
PAGE_SIZE: Final = 250
MAX_PAGE_SIZE: Final = 1000
MAX_CONTEXT: Final = 50
CONTEXT: Final = 3
MAX_ENDPOINT_USERS: Final = 4
REQUEST_RATE: Final = 2.0
REQUEST_TIMEOUT: Final = 30.0
ATTEMPTS: Final = 4
MAX_BACKOFF: Final = 60.0
MAX_RESPONSE_BYTES: Final = 16 * 1024 * 1024
REFERENCE: Final = r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}$"
ENV_PREFIX: Final = "INGEST_"
