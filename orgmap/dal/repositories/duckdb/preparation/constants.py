"""Tier: DAL · Keep the SQL resource lookup local to preparation."""

from functools import cache
from pathlib import Path
from typing import Final

DIRECTORY: Final = Path(__file__).parent


@cache
def sql(name: str) -> str:
    return (DIRECTORY / f"{name}.sql").read_text()
