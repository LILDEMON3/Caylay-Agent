"""Tier: Composition root · Wire the operator CLI to the selected Alembic history."""

from argparse import ArgumentParser, Namespace
from collections.abc import Iterator
from contextlib import contextmanager
from typing import get_args

from alembic import command
from alembic.script import ScriptDirectory
from alembic.util.exc import CommandError
from pydantic import ValidationError
from sqlalchemy import Connection
from sqlalchemy.exc import SQLAlchemyError

from orgmap.app.container import open_databases, registry_operator_settings
from orgmap.dal.migrations import runner
from orgmap.dal.repositories.postgres.connections import migration_route
from orgmap.shared.config import (
    OrganizationMigrationCredentials,
    load_settings,
)
from orgmap.shared.constants import (
    DATABASE_ACTIONS,
    DEFAULT_MIGRATION_ACTION,
    MIGRATION_ACTIONS,
    ORGANIZATION_TARGET,
    REGISTRY_SCHEMA,
    REGISTRY_TARGET,
    TEST_SCHEMA,
)
from orgmap.shared.errors import ConfigurationError, DatabaseRoutingError, MigrationBusyError
from orgmap.shared.models.scope import OrganizationScope
from orgmap.shared.types import Environment


def parse_args() -> Namespace:
    """Keep the original target-first upgrade command while rejecting ambiguous options."""
    parser = ArgumentParser(
        allow_abbrev=False, description="Inspect or migrate one Orgmap database schema."
    )
    parser.add_argument("target", choices=[REGISTRY_TARGET, ORGANIZATION_TARGET])
    parser.add_argument(
        "action",
        nargs="?",
        default=DEFAULT_MIGRATION_ACTION,
        choices=MIGRATION_ACTIONS,
        help="Default: upgrade to head. History, heads and revision work offline.",
    )
    parser.add_argument("--id", help="Registered organization ID")
    parser.add_argument("--env", choices=get_args(Environment.__value__), help="Target schema")
    parser.add_argument("-m", "--message", help="Description for a new revision")
    parser.add_argument("--to", help="Exact downgrade destination or base")
    parser.add_argument(
        "--confirm-downgrade", action="store_true", help="Allow destructive rollback"
    )
    args = parser.parse_args()
    online_org = args.target == ORGANIZATION_TARGET and args.action in DATABASE_ACTIONS
    if online_org and (not args.id or not args.env):
        parser.error("Organization database commands require --id and --env")
    if not online_org and (args.id is not None or args.env is not None):
        parser.error("--id and --env only apply to organization database commands")
    if args.action == "revision":
        if not args.message or not args.message.strip():
            parser.error("revision requires -m MESSAGE")
    elif args.message is not None:
        parser.error("-m is only valid for revision")
    if args.action == "downgrade":
        if not args.to or not args.confirm_downgrade:
            parser.error("downgrade requires --to REVISION and --confirm-downgrade")
    elif args.to is not None or args.confirm_downgrade:
        parser.error("--to and --confirm-downgrade are only valid for downgrade")
    return args


@contextmanager
def registry_connection(*, read_only: bool) -> Iterator[tuple[Connection, str | None]]:
    """Registry inspection uses the normal read-only login."""
    settings = load_settings()
    if not read_only:
        settings = registry_operator_settings(settings)
    with open_databases(settings) as databases, databases.registry() as connection:
        yield connection, None


@contextmanager
def organization_connection(scope: OrganizationScope) -> Iterator[tuple[Connection, str | None]]:
    """Use the registry only for lookup. Never send its login to an organization database."""
    settings = load_settings()
    credentials = OrganizationMigrationCredentials()
    with open_databases(settings) as databases, databases.registry() as registry:
        url, runtime_role = migration_route(registry, scope, credentials)
    with open_databases(settings, {scope: url}) as databases, databases.organization(scope) as conn:
        yield conn, runtime_role


def run(args: Namespace) -> None:
    """Offline commands use the shared organization history without contacting a tenant."""
    schema = REGISTRY_SCHEMA if args.target == REGISTRY_TARGET else args.env or TEST_SCHEMA
    config = runner.migration_config(schema)
    if args.action == "revision":
        command.revision(config, message=args.message)
        return
    if args.action in {"history", "heads"}:
        if not ScriptDirectory.from_config(config).get_heads():
            print("No revisions yet.")
        elif args.action == "history":
            command.history(config)
        else:
            command.heads(config)
        return

    transaction = (
        registry_connection(read_only=args.action == "current")
        if args.target == REGISTRY_TARGET
        else organization_connection(OrganizationScope(organization_id=args.id, env=schema))
    )
    with transaction as (connection, runtime_role):
        if args.action == "upgrade":
            runner.upgrade(connection, schema, runtime_role=runtime_role)
        elif args.action == "downgrade":
            runner.downgrade(connection, schema, args.to)
        runner.show_current(connection, schema)


def main() -> None:
    """Report operator errors without printing database parameters or raw credentials."""
    args = parse_args()
    try:
        run(args)
    except (ConfigurationError, DatabaseRoutingError, MigrationBusyError, CommandError) as exc:
        raise SystemExit(str(exc)) from None
    except ValidationError as exc:
        raise SystemExit(str(exc)) from None
    except SQLAlchemyError as exc:
        raise SystemExit(
            f"Database command failed ({type(exc).__name__}). Check the target and grants."
        ) from None


if __name__ == "__main__":
    main()
