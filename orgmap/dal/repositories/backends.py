"""Tier: DAL · Describe the storage targets without importing drivers or opening files."""

from orgmap.dal.repositories import constants as adapters
from orgmap.shared import constants
from orgmap.shared.capabilities import StorageBackend
from orgmap.shared.registry import Registry

backends = Registry[StorageBackend]()


@backends.register(constants.POSTGRES)
class PostgresBackend(StorageBackend):
    dialect = adapters.POSTGRES_DIALECT
    stores = adapters.POSTGRES_STORES
    capabilities = adapters.POSTGRES_CAPABILITIES


@backends.register(constants.DUCKDB)
class DuckDBBackend(StorageBackend):
    dialect = adapters.DUCKDB_DIALECT
    stores = adapters.DUCKDB_STORES
    capabilities = adapters.DUCKDB_CAPABILITIES
