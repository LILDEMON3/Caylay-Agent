"""Tier: DAL · Store evidence-backed final results beyond the working volume TTL."""

from alembic import context, op
from psycopg import sql

from orgmap.shared.sql.constants import MIGRATIONS

revision: str = "o0002_results"
down_revision: str = "o0001_run_storage"


def upgrade() -> None:
    """Bind grants to this schema's registered runtime login in the same transaction."""
    attributes = context.config.attributes
    role = attributes.get("runtime_role")
    if not role:
        raise ValueError("Organization migration requires a registered runtime role")
    template = (MIGRATIONS / "organization" / f"{revision}.sql").read_text(encoding="utf-8")
    # GRANT accepts identifiers, which cannot be supplied as ordinary value parameters.
    statement = sql.SQL(template).format(
        schema=sql.Identifier(attributes["schema"]), runtime_role=sql.Identifier(role)
    )
    op.get_bind().exec_driver_sql(statement.as_string(), execution_options={"no_parameters": True})


def downgrade() -> None:
    """Remove dependent tables first without cascading into unrelated objects."""
    schema = context.config.attributes["schema"]
    op.drop_table("tree_snapshots", schema=schema)
