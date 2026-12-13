"""Tier: DAL · Read-only shared prompts and skills curated by the registry operator."""

from alembic import op

from orgmap.shared.sql.constants import MIGRATIONS

revision: str = "r0002_base"
down_revision: str = "r0001_organizations"


def upgrade() -> None:
    """Keep the reviewed DDL together with its revision and independent of application models."""
    statement = (MIGRATIONS / "registry" / f"{revision}.sql").read_text(encoding="utf-8")
    op.get_bind().exec_driver_sql(statement, execution_options={"no_parameters": True})


def downgrade() -> None:
    """Remove shared originals. Organization copies remain intact."""
    op.drop_table("base_versions", schema="public")
