"""Tier: DAL · Store manually provisioned organization routes in the registry."""

from alembic import op

from orgmap.shared.sql.constants import MIGRATIONS

revision: str = "r0001_organizations"
down_revision: str | None = None


def upgrade() -> None:
    """Keep the reviewed DDL together with its revision and independent of application models."""
    statement = (MIGRATIONS / "registry" / f"{revision}.sql").read_text(encoding="utf-8")
    op.get_bind().exec_driver_sql(statement, execution_options={"no_parameters": True})


def downgrade() -> None:
    """Dropping the initial table removes all registered routes."""
    op.drop_table("organizations", schema="public")
