"""Tier: DAL · Keep adapter declarations separate from portable storage requirements."""

from typing import Final

from orgmap.shared.constants import DUCKDB, Capability

POSTGRES_DIALECT: Final = "postgresql"
DUCKDB_DIALECT: Final = DUCKDB
POSTGRES_STORES: Final = frozenset(
    {
        "raw_payloads",
        "conversations",
        "segments",
        "edges",
        "claims",
        "queue",
        "board",
        "versions",
        "ratings",
        "audit",
    }
)
POSTGRES_CAPABILITIES: Final = frozenset(
    {
        Capability.TRANSACTIONS,
        Capability.ROW_LOCKING,
        Capability.NOTIFICATIONS,
        Capability.FULL_TEXT_SEARCH,
        Capability.READ_ONLY_ROLES,
    }
)
DUCKDB_STORES: Final = frozenset({"edges"})
DUCKDB_CAPABILITIES: Final = frozenset({Capability.TRANSACTIONS})
