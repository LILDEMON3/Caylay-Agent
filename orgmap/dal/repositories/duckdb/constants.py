"""Tier: DAL · Keep volume layout and DuckDB limits in one location."""

from typing import Final

from orgmap.shared.sql.constants import DUCKDB

DATABASE_FILE: Final = "intermediate.duckdb"
LOCK_SUFFIX: Final = ".lock"
LOCK_POLL_S: Final = 0.05
SQL_DIR: Final = DUCKDB / "edges"
CREATE_EDGES: Final = SQL_DIR / "create_edges.sql"
REMOVE_LAYER: Final = SQL_DIR / "remove_layer.sql"
WRITE_EDGES: Final = SQL_DIR / "write_edges.sql"
READ_EDGES: Final = SQL_DIR / "read_edges.sql"
COUNT_EDGES: Final = SQL_DIR / "count_edges.sql"
