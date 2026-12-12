"""Tier: DAL · Store manually provisioned organization routes in the registry."""

from pathlib import Path

from alembic import op

revision: str = "r0001_organizations"
down_revision: str | None = None


def upgrade() -> None:
    """Keep the reviewed DDL together with its revision and independent of application models."""
    statement = Path(__file__).with_suffix(".sql").read_text(encoding="utf-8")
    op.get_bind().exec_driver_sql(statement, execution_options={"no_parameters": True})


def downgrade() -> None:
    """Dropping the initial table removes all registered routes."""
    op.drop_table("organizations", schema="public")
