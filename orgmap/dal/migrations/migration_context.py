"""Tier: DAL · Run Alembic on the caller's live connection without a second login."""

from alembic import context

from orgmap.shared.errors import DatabaseRoutingError


def run_schema_command() -> None:
    """Keep inspection and upgrades on the same schema-specific version table."""
    attributes = context.config.attributes
    connection = attributes.get("connection")
    if connection is None or not connection.in_transaction():
        raise DatabaseRoutingError("Use the migration runner with an active transaction")
    context.configure(connection=connection, version_table_schema=attributes["schema"])
    with context.begin_transaction():
        context.run_migrations()
