"""Tier: DAL · Recheck terminal state and lock the run before expiring intermediate data."""

from shutil import rmtree

from orgmap.dal.repositories.duckdb.workspace import VolumeWorkspace
from orgmap.dal.repositories.postgres import constants as sql
from orgmap.dal.repositories.postgres.connections import PostgresConnections, statement
from orgmap.shared.models.scope import OrganizationScope, RunScope


def sweep(db: PostgresConnections, volume: VolumeWorkspace, scope: OrganizationScope) -> int:
    """Lock the volume first, the same order used by workspace commits."""
    with db.organization(scope) as conn:
        conn.execute(statement(sql.SCHEDULE_CLEANUP))
        tasks = conn.execute(statement(sql.DUE_CLEANUP), {"batch": sql.CLEANUP_BATCH}).all()
    completed = 0
    for run_id, category in tasks:
        run = RunScope(**scope.model_dump(), run_id=run_id)
        params = {"run_id": run_id, "category": category}
        with volume.exclusive(run) as directory, db.organization(run) as conn:
            if not conn.scalar(statement(sql.LOCK_CLEANUP), params):
                continue
            # A crash after file removal is recoverable by repeating the metadata transaction.
            if directory.exists():
                rmtree(directory)
            if conn.scalar(statement(sql.HAS_AGENTS)):
                conn.execute(statement(sql.CLEANUP_AGENTS), params)
            conn.execute(statement(sql.FINISH_CLEANUP), params)
            completed += 1
    return completed
