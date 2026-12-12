"""Tier: DAL · Keep manual registry changes inside the operator's transaction."""

from collections.abc import Iterator

from sqlalchemy import URL, Connection

from orgmap.dal.repositories.postgres import constants
from orgmap.dal.repositories.postgres.connections import check_endpoint, runtime_url, statement
from orgmap.shared.constants import PROD_SCHEMA, TEST_SCHEMA, OrganizationStatus
from orgmap.shared.errors import DatabaseRoutingError
from orgmap.shared.models.organization import OrganizationRecord, OrganizationRegistration
from orgmap.shared.models.scope import OrganizationScope


def runtime_routes(record: OrganizationRegistration) -> dict[OrganizationScope, URL]:
    """Verify exactly the same login selection that runtime routing will use."""
    routes = {}
    for env in (TEST_SCHEMA, PROD_SCHEMA):
        scope = OrganizationScope(organization_id=record.organization_id, env=env)
        routes[scope] = runtime_url(record, scope)
    return routes


def register(connection: Connection, record: OrganizationRegistration) -> None:
    """Leave uniqueness to PostgreSQL so racing registrations cannot replace each other."""
    for url in runtime_routes(record).values():
        check_endpoint(connection.engine.url, url)
    connection.execute(statement(constants.REGISTER_ORGANIZATION), record.model_dump())


def list_organizations(connection: Connection) -> Iterator[OrganizationRecord]:
    """Only expose the fields in the registry contract."""
    for row in connection.execute(statement(constants.LIST_ORGANIZATIONS)).mappings():
        yield OrganizationRecord.model_validate(row)


def lock_organization(connection: Connection, organization_id: str) -> OrganizationRecord:
    """Keep the checked endpoint stable until activation commits."""
    row = (
        connection.execute(
            statement(constants.LOCK_ORGANIZATION), {"organization_id": organization_id}
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise DatabaseRoutingError("Organization is not registered")
    return OrganizationRecord.model_validate(row)


def set_status(connection: Connection, organization_id: str, status: OrganizationStatus) -> None:
    """Allow disabling even if the organization database is unavailable."""
    params = {"organization_id": organization_id, "status": status.value}
    if connection.scalar(statement(constants.SET_ORGANIZATION_STATUS), params) is None:
        raise DatabaseRoutingError("Organization is not registered")
