"""Tier: Composition root · Process one bounded batch per active organization from a CronJob."""

from argparse import ArgumentParser
from typing import get_args

from orgmap.app.container import open_runtime_databases
from orgmap.app.storage import build_workspace
from orgmap.dal.repositories.postgres.queue import PostgresQueue
from orgmap.dal.repositories.postgres.retention import sweep
from orgmap.shared.config import load_settings
from orgmap.shared.types import Environment


def main() -> None:
    parser = ArgumentParser(description="Expire due run intermediates, retaining final snapshots")
    parser.add_argument("--env", required=True, choices=get_args(Environment.__value__))
    args = parser.parse_args()
    settings = load_settings()
    failed = 0
    with open_runtime_databases(settings) as db:
        volume = build_workspace(db, settings)
        for scope in PostgresQueue(db).active(args.env):
            try:
                count = sweep(db, volume, scope)
                print(f"{scope.organization_id!r} expired {count} workspaces")
            except Exception as exc:
                # Continue through an individual tenant outage and let the scheduler retry.
                print(f"{scope.organization_id!r} cleanup deferred ({type(exc).__name__})")
                failed += 1
    if failed:
        raise SystemExit(f"Cleanup incomplete for {failed} organizations")


if __name__ == "__main__":
    main()
