"""Tier: DAL · Locate PostgreSQL resources independently of the process working directory."""

from pathlib import Path
from typing import Final

DRIVER: Final = "postgresql+psycopg"
SQL_DIR: Final = Path(__file__).parent / "sql"
SET_LOCAL_SCHEMA: Final = SQL_DIR / "set_local_schema.sql"
CHECK_ROUTE: Final = SQL_DIR / "check_route.sql"
MIGRATION_ROUTE: Final = SQL_DIR / "migration_route.sql"
REGISTER_ORGANIZATION: Final = SQL_DIR / "register_organization.sql"
LIST_ORGANIZATIONS: Final = SQL_DIR / "list_organizations.sql"
LOCK_ORGANIZATION: Final = SQL_DIR / "lock_organization.sql"
SET_ORGANIZATION_STATUS: Final = SQL_DIR / "set_organization_status.sql"
ACTIVE_ROUTE: Final = SQL_DIR / "active_route.sql"
REMOVE_LAYER: Final = SQL_DIR / "remove_layer.sql"
WRITE_EDGES: Final = SQL_DIR / "write_edges.sql"
READ_EDGES: Final = SQL_DIR / "read_edges.sql"
COUNT_EDGES: Final = SQL_DIR / "count_edges.sql"
