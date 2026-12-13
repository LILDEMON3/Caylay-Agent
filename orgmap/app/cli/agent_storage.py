"""Tier: Composition root · Initialize optional agent persistence with the migrator login."""

import asyncio
from argparse import ArgumentParser

from orgmap.app.container import open_databases
from orgmap.dal.gateways.agents.checkpoints import install
from orgmap.dal.repositories.postgres.connections import migration_route
from orgmap.shared.config import OrganizationMigrationCredentials, load_settings
from orgmap.shared.models.scope import OrganizationScope


def main() -> None:
    parser = ArgumentParser(allow_abbrev=False)
    parser.add_argument("--id", required=True)
    parser.add_argument("--env", required=True, choices=["test", "prod"])
    args = parser.parse_args()
    scope = OrganizationScope(organization_id=args.id, env=args.env)
    with open_databases(load_settings()) as db, db.registry() as registry:
        url, runtime = migration_route(registry, scope, OrganizationMigrationCredentials())
    asyncio.run(install(scope, url, runtime))


if __name__ == "__main__":
    main()
