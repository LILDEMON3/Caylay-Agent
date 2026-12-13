"""Tier: Composition root · Let an operator inspect both environments without inserting data."""

from argparse import ArgumentParser

from alembic.util.exc import CommandError
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from orgmap.app.container import open_runtime_databases
from orgmap.dal.migrations.runner import verify_organization_schema
from orgmap.shared.config import load_settings
from orgmap.shared.constants import PROD_SCHEMA, TEST_SCHEMA
from orgmap.shared.errors import ConfigurationError, DatabaseRoutingError
from orgmap.shared.models.scope import OrganizationScope


def inspect_routes(first: str, second: str) -> None:
    """Resolve via the same runtime login path as a worker, including the active check."""
    if first == second:
        raise ConfigurationError("Supply two different registered organization IDs")
    owners: dict[tuple[str, int | None, str | None], str] = {}
    with open_runtime_databases(load_settings()) as db:
        for organization in (first, second):
            for env in (TEST_SCHEMA, PROD_SCHEMA):
                scope = OrganizationScope(organization_id=organization, env=env)
                with db.organization(scope) as connection:
                    revision = verify_organization_schema(connection, env)
                    url = connection.engine.url
                    key = ((url.host or "").casefold(), url.port, url.database)
                    if owners.setdefault(key, organization) != organization:
                        raise DatabaseRoutingError("Organizations share a database endpoint")
                    print(f"{organization!r} {env} {url.database!r} {url.username!r} {revision}")
    if len(owners) != 2:
        raise DatabaseRoutingError("Expected a stable endpoint per organization")


def main() -> None:
    parser = ArgumentParser(description="Inspect two active organizations and their schema grants")
    parser.add_argument("first")
    parser.add_argument("second")
    args = parser.parse_args()
    try:
        inspect_routes(args.first, args.second)
    except (DatabaseRoutingError, ConfigurationError, CommandError, ValidationError) as exc:
        raise SystemExit(str(exc)) from None
    except SQLAlchemyError as exc:
        raise SystemExit(f"Route inspection failed ({type(exc).__name__})") from None


if __name__ == "__main__":
    main()
