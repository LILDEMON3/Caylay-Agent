"""Tier: DAL · Read immutable DuckDB statements once per process."""

from functools import cache
from pathlib import Path
from typing import Final

DIRECTORY: Final = Path(__file__).parent
NAMED_STATEMENT: Final = "-- name: "


@cache
def operations() -> dict[str, str]:
    blocks = (DIRECTORY / "operations.sql").read_text().split(NAMED_STATEMENT)
    return dict(block.strip().split("\n", 1) for block in blocks if block.strip())


@cache
def sql(name: str) -> str:
    if name in operations():
        return operations()[name]
    return (DIRECTORY / f"{name}.sql").read_text()
