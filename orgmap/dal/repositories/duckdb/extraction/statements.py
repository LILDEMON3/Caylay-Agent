"""Tier: DAL · Cache packaged statements only, never run data or connection handles."""

from functools import cache

from orgmap.shared.sql.constants import DUCKDB


@cache
def sql(name: str) -> str:
    return (DUCKDB / "extraction" / (name + ".sql")).read_text(encoding="utf-8")
