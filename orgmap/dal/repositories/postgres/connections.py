"""Tier: DAL · Bind each transaction to a trusted pool and a transaction-local schema."""

from collections.abc import Callable, Iterator, Mapping
from contextlib import AbstractContextManager, contextmanager
from contextvars import ContextVar
from functools import cache
from pathlib import Path

from sqlalchemy import URL, Connection, Engine, create_engine, text
from sqlalchemy.sql import TextClause

from orgmap.dal.repositories.postgres import constants
from orgmap.shared.config import MigrationCredentials, Settings
from orgmap.shared.constants import (
    DEFAULT_PORT,
    PROD_SCHEMA,
    REGISTRY_SCHEMA,
    TEST_SCHEMA,
    OrganizationStatus,
)
from orgmap.shared.errors import DatabaseRoutingError, LeaseLostError
from orgmap.shared.models.jobs import JobLease
from orgmap.shared.models.organization import OrganizationRecord, OrganizationRegistration
from orgmap.shared.models.scope import OrganizationScope, RunScope


def registry_url(settings: Settings) -> URL:
    """Keep credentials out of string interpolation, including passwords with URL delimiters."""
    password = settings.registry_password
    return URL.create(
        constants.DRIVER,
        username=settings.registry_user,
        password=password.get_secret_value() if password else None,
        host=settings.registry_host,
        port=settings.registry_port,
        database=settings.registry_database,
    )


@contextmanager
def open_pool(url: URL, settings: Settings) -> Iterator[Engine]:
    """Allocate lazily and dispose on shutdown, including partial startup failures."""
    if url.drivername != constants.DRIVER or not url.database or not url.username:
        raise DatabaseRoutingError("Expected a PostgreSQL psycopg URL with database and login")
    engine = create_engine(
        url,
        pool_pre_ping=settings.pool_pre_ping,
        pool_size=settings.pool_size,
        max_overflow=settings.pool_max_overflow,
        pool_timeout=settings.pool_timeout_s,
        connect_args={"connect_timeout": settings.connect_timeout_s},
        hide_parameters=True,
    )
    try:
        yield engine
    finally:
        engine.dispose()


@cache
def statement(path: Path) -> TextClause:
    """Reuse immutable SQL templates across transactions, binding values on each execution."""
    return text(path.read_text(encoding="utf-8"))


@contextmanager
def _transaction(engine: Engine, schema: str) -> Iterator[Connection]:
    """Check effective routing before handing the connection to a repository."""
    with engine.begin() as connection:
        connection.execute(statement(constants.SET_LOCAL_SCHEMA), {"schema": schema})
        expected = {"database": engine.url.database, "schema": schema, "login": engine.url.username}
        if not connection.scalar(statement(constants.CHECK_ROUTE), expected):
            raise DatabaseRoutingError(
                "Database, login or schema does not match the requested route"
            )
        yield connection


def _database_key(url: URL) -> tuple[str, int, str]:
    """Normalize the explicit endpoint so different users cannot mask a shared database."""
    if not url.host or not url.database or url.query.get("host") or url.query.get("dbname"):
        raise DatabaseRoutingError("Database routes require an explicit, unambiguous endpoint")
    return url.host.casefold(), url.port or DEFAULT_PORT, url.database


def runtime_url(route: OrganizationRegistration, scope: OrganizationScope) -> URL:
    """Use the registered login and let libpq obtain its password from the passfile."""
    if route.organization_id != scope.organization_id:
        raise DatabaseRoutingError("Organization does not match the requested route")
    logins = {TEST_SCHEMA: route.test_user, PROD_SCHEMA: route.prod_user}
    return URL.create(
        constants.DRIVER,
        username=logins[scope.env],
        host=route.db_host,
        port=route.db_port,
        database=route.db_name,
    )


def check_endpoint(registry: URL, target: URL) -> None:
    """A different login must never turn the registry into an organization database."""
    if _database_key(registry) == _database_key(target):
        raise DatabaseRoutingError("Organization and registry databases must be separate")


class PostgresConnections:
    """Use only routes supplied by the composition root, never request-derived URLs."""

    def __init__(
        self,
        registry: Engine,
        routes: Mapping[OrganizationScope, Engine],
        *,
        runtime_pool: Callable[[URL], Engine] | None = None,
    ) -> None:
        if runtime_pool is not None and routes:
            raise DatabaseRoutingError("Runtime routing cannot use operator overrides")
        self._runtime_pool = runtime_pool
        owners: dict[tuple[str, int, str], str | None] = {_database_key(registry.url): None}
        for scope, pool in routes.items():
            key = _database_key(pool.url)
            if owners.setdefault(key, scope.organization_id) != scope.organization_id:
                raise DatabaseRoutingError("Database endpoint assigned to multiple owners")
        self._lease: ContextVar[JobLease | None] = ContextVar("job_lease", default=None)
        self._registry = registry
        self._routes = dict(routes)

    def registry(self) -> AbstractContextManager[Connection]:
        return _transaction(self._registry, REGISTRY_SCHEMA)

    @contextmanager
    def organization(self, scope: OrganizationScope) -> Iterator[Connection]:
        """Authorize at context entry. Run IDs remain the repository's responsibility."""
        key = OrganizationScope(organization_id=scope.organization_id, env=scope.env)
        if self._runtime_pool is not None:
            pool = self._runtime_pool(self._active_url(key))
        elif key in self._routes:
            pool = self._routes[key]
        else:
            raise DatabaseRoutingError("Organization and environment have no configured route")
        with _transaction(pool, key.env) as connection:
            yield connection
            self.fence(connection, scope)

    @contextmanager
    def executing(self, lease: JobLease) -> Iterator[None]:
        """Install a transaction fence only for this worker task."""
        previous = self._lease.set(lease)
        try:
            yield
        finally:
            self._lease.reset(previous)

    def fence(self, connection: Connection, scope: OrganizationScope) -> None:
        """Check at publication, keeping the lease locked until commit or rollback."""
        lease = self._lease.get()
        if lease is None:
            return
        if (
            scope.organization_id != lease.scope.organization_id
            or scope.env != lease.scope.env
            or (isinstance(scope, RunScope) and scope.run_id != lease.scope.run_id)
        ):
            raise LeaseLostError("Worker attempted to change scope")
        params = {"job_id": lease.job_id, "run_id": lease.scope.run_id, "token": lease.lease_token}
        if not connection.scalar(statement(constants.JOB_FENCE), params):
            raise LeaseLostError("Worker lease expired or changed")

    def _active_url(self, scope: OrganizationScope) -> URL:
        """Release the registry checkout before waiting for an organization pool."""
        params = {
            "organization_id": scope.organization_id,
            "status": OrganizationStatus.ACTIVE.value,
        }
        with self.registry() as registry:
            row = (
                registry.execute(statement(constants.ACTIVE_ROUTE), params).mappings().one_or_none()
            )
            if row is None:
                raise DatabaseRoutingError("Organization is disabled or unregistered")
            url = runtime_url(OrganizationRecord.model_validate(row), scope)
            check_endpoint(self._registry.url, url)
            return url


def migration_route(
    connection: Connection, scope: OrganizationScope, credentials: MigrationCredentials
) -> tuple[URL, str]:
    """Resolve only registered endpoints and reject the runtime logins for schema work."""
    route = connection.execute(
        statement(constants.MIGRATION_ROUTE), {"organization_id": scope.organization_id}
    ).one_or_none()
    if route is None:
        raise DatabaseRoutingError("Organization is not registered")
    if credentials.user in (route.test_user, route.prod_user):
        raise DatabaseRoutingError("Organization migrations require a separate login")
    url = URL.create(
        constants.DRIVER,
        username=credentials.user,
        password=credentials.password.get_secret_value(),
        host=route.db_host,
        port=route.db_port,
        database=route.db_name,
    )
    runtime_logins = {TEST_SCHEMA: route.test_user, PROD_SCHEMA: route.prod_user}
    return url, runtime_logins[scope.env]
