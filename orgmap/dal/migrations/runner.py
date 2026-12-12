"""Tier: DAL · Run one schema upgrade at a time on an injected PostgreSQL transaction."""

from io import StringIO

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Connection, text

from orgmap.dal.migrations import constants
from orgmap.shared.errors import ConfigurationError, DatabaseRoutingError, MigrationBusyError


def migration_config(schema: str) -> Config:
    """Share a revision directory across organization schemas while keeping registry DDL separate."""
    if schema not in constants.HISTORIES:
        raise DatabaseRoutingError("Unknown migration schema")
    config = Config()
    config.set_main_option("script_location", str(constants.ROOT))
    config.set_main_option("path_separator", "os")
    config.set_main_option("version_locations", str(constants.HISTORIES[schema]))
    config.attributes["schema"] = schema
    return config


def _connected_config(connection: Connection, schema: str) -> Config:
    """Reuse the caller's transaction so the lock and DDL have the same lifetime."""
    config = migration_config(schema)
    if not connection.in_transaction():
        raise DatabaseRoutingError("Migration requires an existing transaction")
    query = text(constants.CHECK_TARGET.read_text(encoding="utf-8"))
    if not connection.scalar(query, {"database": connection.engine.url.database, "schema": schema}):
        raise DatabaseRoutingError("Migration target differs from the active database or schema")
    config.attributes["connection"] = connection
    return config


def show_current(connection: Connection, schema: str) -> None:
    """Inspect an uninitialized database without creating Alembic's version table."""
    config = _connected_config(connection, schema)
    output = StringIO()
    config.stdout = output
    command.current(config)
    print(output.getvalue().strip() or constants.BASE)


def _lock(connection: Connection) -> None:
    """Serialize both directions of schema change using the same transaction lock."""
    lock = text(constants.LOCK_SQL.read_text(encoding="utf-8"))
    if not connection.scalar(lock, {"lock_key": constants.LOCK_KEY}):
        raise MigrationBusyError("Another migration owns this database. Retry later.")


def upgrade(connection: Connection, schema: str, *, runtime_role: str | None = None) -> None:
    """Avoid creating a version table when the history is empty."""
    config = _connected_config(connection, schema)
    if ScriptDirectory.from_config(config).get_current_head() is None:
        return
    _lock(connection)
    if schema in constants.OTHER_SCHEMA and not runtime_role:
        raise ConfigurationError("Organization upgrade requires a registered runtime login")
    config.attributes["runtime_role"] = runtime_role
    command.upgrade(config, constants.HEAD)
    if schema in constants.OTHER_SCHEMA and runtime_role:
        _verify_access(connection, schema, runtime_role)


def _verify_access(connection: Connection, schema: str, runtime_role: str) -> None:
    """Use the same effective privilege checks at upgrade and activation."""
    query = text(constants.CHECK_RUNTIME_ACCESS.read_text(encoding="utf-8"))
    params = {
        "runtime_role": runtime_role,
        "schema": schema,
        "other_schema": constants.OTHER_SCHEMA[schema],
    }
    if not connection.scalar(query, params):
        raise DatabaseRoutingError("Check runtime CONNECT and schema isolation before retrying")


def verify_organization_schema(connection: Connection, schema: str) -> str:
    """Require the runtime login to see exactly this release's organization revision."""
    login = connection.engine.url.username
    if schema not in constants.OTHER_SCHEMA or not login:
        raise DatabaseRoutingError("Expected an organization schema and runtime login")
    config = _connected_config(connection, schema)
    _verify_access(connection, schema, login)
    expected = ScriptDirectory.from_config(config).get_current_head()
    context = MigrationContext.configure(connection, opts={"version_table_schema": schema})
    if expected is None or context.get_current_heads() != (expected,):
        raise DatabaseRoutingError(f"Upgrade the {schema} schema to the repository head")
    return expected


def downgrade(connection: Connection, schema: str, target: str) -> None:
    """Require an exact revision ID so a newly added revision cannot shift the target."""
    config = _connected_config(connection, schema)
    scripts = ScriptDirectory.from_config(config)
    revisions = {script.revision for script in scripts.walk_revisions()}
    if not revisions or target not in revisions | {constants.BASE}:
        raise ConfigurationError("Choose an exact revision from history or base")
    _lock(connection)
    command.downgrade(config, target)
