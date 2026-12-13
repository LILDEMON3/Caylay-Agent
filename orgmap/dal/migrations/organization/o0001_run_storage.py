"""Tier: DAL · Create run storage, worker coordination and cleanup tracking per schema."""

from alembic import context, op
from psycopg import sql

from orgmap.shared.sql.constants import MIGRATIONS

revision: str = "o0001_run_storage"
down_revision: str | None = None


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
    op.drop_table("cleanup_tasks", schema=schema)
    op.drop_table("retention_policies", schema=schema)
    op.drop_table("graph_edges", schema=schema)
    op.drop_table("jobs", schema=schema)
    op.drop_table("run_checkpoints", schema=schema)
    op.drop_table("run_leases", schema=schema)
    op.drop_table("runs", schema=schema)
