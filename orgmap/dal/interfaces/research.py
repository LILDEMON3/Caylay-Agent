"""Tier: DAL · Stage 7 named operations share a single transaction for each mutation."""

from contextlib import AbstractContextManager
from typing import Protocol

from orgmap.shared.models.research import Data
from orgmap.shared.models.scope import RunScope


class ResearchSession(Protocol):
    def rows(self, operation: str, **params: object) -> list[Data]: ...
    def write(self, operation: str, **params: object) -> None: ...


class ResearchStore(Protocol):
    def transaction(self, scope: RunScope) -> AbstractContextManager[ResearchSession]: ...
    def audit(self, scope: RunScope, **params: object) -> None: ...


class Versions(Protocol):
    def pinned(self, scope: RunScope, kind: str, name: str) -> str | None: ...
    def pin_default(self, scope: RunScope, kind: str, name: str, body: str) -> str: ...
