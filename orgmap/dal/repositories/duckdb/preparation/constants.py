"""Tier: DAL · Keep the SQL resource lookup local to preparation."""

from functools import cache
from typing import Final

from orgmap.shared.sql.constants import DUCKDB

DIRECTORY: Final = DUCKDB / "preparation"


@cache
def sql(name: str) -> str:
    return (DIRECTORY / f"{name}.sql").read_text()
