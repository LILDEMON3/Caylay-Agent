"""Tier: DAL · Keep volume management separate from run-scoped intermediate tables."""

from contextlib import AbstractContextManager
from typing import Protocol

from duckdb import DuckDBPyConnection

from orgmap.shared.models.scope import RunScope


class Workspace(Protocol):
    def connect(self, scope: RunScope) -> AbstractContextManager[DuckDBPyConnection]:
        """Own one short exclusive transaction. Release before network I/O."""
        ...
