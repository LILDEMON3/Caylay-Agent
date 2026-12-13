"""Tier: DAL · Reuse immutable query text while binding fresh values in each transaction."""

from functools import cache

from orgmap.shared.sql.constants import DUCKDB


@cache
def sql(name: str) -> str:
    return (DUCKDB / "entities" / (name + ".sql")).read_text(encoding="utf-8")
