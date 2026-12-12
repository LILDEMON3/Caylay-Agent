"""Tier: Composition root · Wire manual registration and verification to PostgreSQL."""

from argparse import ArgumentParser, Namespace
from typing import get_args

from alembic.util.exc import CommandError
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from orgmap.app.container import open_databases, open_runtime_databases, registry_operator_settings
from orgmap.dal.migrations.runner import verify_organization_schema
from orgmap.dal.repositories.postgres import organizations
from orgmap.shared.config import Settings, load_settings
from orgmap.shared.constants import DEFAULT_PORT, OrganizationAction, OrganizationStatus
from orgmap.shared.errors import ConfigurationError, DatabaseRoutingError
from orgmap.shared.models.organization import OrganizationRecord, OrganizationRegistration
from orgmap.shared.models.scope import OrganizationScope
from orgmap.shared.types import Environment


def parse_args() -> Namespace:
    """Keep passwords and migration credentials out of process arguments."""
    parser = ArgumentParser(description="Manage existing organization databases in the registry.")
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser(OrganizationAction.LIST, help="List registered organizations")
    register = commands.add_parser(
        OrganizationAction.REGISTER, allow_abbrev=False, help="Add a disabled route"
    )
    register.add_argument("--id", required=True)
    register.add_argument("--name", required=True)
    register.add_argument("--host", required=True)
    register.add_argument("--port", type=int, default=DEFAULT_PORT)
    register.add_argument("--database", required=True)
    register.add_argument("--test-user", required=True)
    register.add_argument("--prod-user", required=True)
    enable = commands.add_parser(
        OrganizationAction.ENABLE, allow_abbrev=False, help="Verify both schemas and activate"
    )
    disable = commands.add_parser(
        OrganizationAction.DISABLE, allow_abbrev=False, help="Block new runtime lookups"
    )
    check = commands.add_parser(
        OrganizationAction.CHECK, allow_abbrev=False, help="Verify one active runtime route"
    )
    for command in (enable, disable, check):
        command.add_argument("--id", required=True)
    check.add_argument("--env", required=True, choices=get_args(Environment.__value__))
    return parser.parse_args()


def verify_both(settings: Settings, record: OrganizationRecord) -> None:
    """Allow an operator to check a disabled route before exposing it to workers."""
    routes = organizations.runtime_routes(record)
    with open_databases(settings, routes) as databases:
        for scope in routes:
            with databases.organization(scope) as connection:
                verify_organization_schema(connection, scope.env)


def run(args: Namespace) -> None:
    """Use the read-only registry identity unless the operation explicitly changes state."""
    settings = load_settings()
    action = OrganizationAction(args.action)
    if action == OrganizationAction.LIST:
        with open_databases(settings) as databases, databases.registry() as registry:
            for record in organizations.list_organizations(registry):
                print(record.model_dump_json())
        return
    if action == OrganizationAction.CHECK:
        scope = OrganizationScope(organization_id=args.id, env=args.env)
        with (
            open_runtime_databases(settings) as databases,
            databases.organization(scope) as connection,
        ):
            revision = verify_organization_schema(connection, scope.env)
        print(f"{scope.env} verified at {revision}")
        return

    writer = registry_operator_settings(settings)
    with open_databases(writer) as databases, databases.registry() as registry:
        status = OrganizationStatus.DISABLED
        if action == OrganizationAction.REGISTER:
            registration = OrganizationRegistration(
                organization_id=args.id,
                name=args.name,
                db_host=args.host,
                db_port=args.port,
                db_name=args.database,
                test_user=args.test_user,
                prod_user=args.prod_user,
            )
            organizations.register(registry, registration)
        else:
            if action == OrganizationAction.ENABLE:
                record = organizations.lock_organization(registry, args.id)
                verify_both(settings, record)
                status = OrganizationStatus.ACTIVE
            organizations.set_status(registry, args.id, status)
    print(f"Organization status: {status.value}")


def main() -> None:
    """Keep SQL parameters and server diagnostics out of operator output."""
    args = parse_args()
    try:
        run(args)
    except (ConfigurationError, DatabaseRoutingError, CommandError, ValidationError) as exc:
        raise SystemExit(str(exc)) from None
    except IntegrityError:
        raise SystemExit(
            "Registry constraint failed. Check the organization ID, endpoint and logins."
        ) from None
    except SQLAlchemyError as exc:
        raise SystemExit(
            f"Database command failed ({type(exc).__name__}). Check routing, logins and grants."
        ) from None


if __name__ == "__main__":
    main()
