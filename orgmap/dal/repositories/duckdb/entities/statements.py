"""Tier: DAL · Reuse immutable query text while binding fresh values in each transaction."""

from functools import cache
from pathlib import Path


@cache
def sql(name: str) -> str:
    return Path(__file__).with_name(name + ".sql").read_text(encoding="utf-8")
