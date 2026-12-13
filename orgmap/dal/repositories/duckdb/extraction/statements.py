"""Tier: DAL · Cache packaged statements only, never run data or connection handles."""

from functools import cache
from pathlib import Path


@cache
def sql(name: str) -> str:
    return Path(__file__).with_name(name + ".sql").read_text(encoding="utf-8")
