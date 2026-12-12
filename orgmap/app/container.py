"""Tier: Composition root · Resolve storage and own the lifetime of each database pool."""

from collections.abc import Iterator, Mapping
from contextlib import ExitStack, contextmanager
from threading import Lock

from sqlalchemy import URL, Engine

from orgmap.dal.repositories.backends import backends
from orgmap.dal.repositories.postgres.connections import (
    PostgresConnections,
    open_pool,
    registry_url,
)
from orgmap.shared.capabilities import StorageBackend, resolve_storage
from orgmap.shared.config import MigrationCredentials, Settings
from orgmap.shared.errors import ConfigurationError
from orgmap.shared.models.scope import OrganizationScope


def plan_storage(settings: Settings) -> dict[str, type[StorageBackend]]:
    """Use the same preflight for the API and every worker replica."""
    return resolve_storage(settings.stores, backends)


@contextmanager
def open_databases(
    settings: Settings, routes: Mapping[OrganizationScope, URL] | None = None
) -> Iterator[PostgresConnections]:
    """Open once per process. Routes come from trusted deployment configuration."""
    plan_storage(settings)
    with ExitStack() as stack:
        registry = stack.enter_context(open_pool(registry_url(settings), settings))
        pools = {
            scope: stack.enter_context(open_pool(url, settings))
            for scope, url in (routes or {}).items()
        }
        yield PostgresConnections(registry, pools)


def registry_operator_settings(settings: Settings) -> Settings:
    """Load the separate writer identity only for explicit operator commands."""
    credentials = MigrationCredentials()
    if credentials.user == settings.registry_user:
        raise ConfigurationError("Registry writes require a separate login")
    return settings.model_copy(
        update={"registry_user": credentials.user, "registry_password": credentials.password}
    )


@contextmanager
def open_runtime_databases(settings: Settings) -> Iterator[PostgresConnections]:
    """Share lazy pools across runs while checking the registry on each transaction."""
    plan_storage(settings)
    with ExitStack() as stack:
        registry = stack.enter_context(open_pool(registry_url(settings), settings))
        pools: dict[URL, Engine] = {}
        lock = Lock()

        def runtime_pool(url: URL) -> Engine:
            # Engine construction is lazy. No database I/O occurs under this lock.
            with lock:
                if url not in pools:
                    pools[url] = stack.enter_context(open_pool(url, settings))
                return pools[url]

        yield PostgresConnections(registry, {}, runtime_pool=runtime_pool)
