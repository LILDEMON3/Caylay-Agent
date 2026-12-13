"""Tier: DAL · Entity preparation may only propose reviewable groups and supporting signals."""

from collections.abc import Iterable
from typing import Protocol

from orgmap.shared.entity_config import EntitySettings
from orgmap.shared.models.entities import Grouping, Mention
from orgmap.shared.models.scope import RunScope


class Signals(Protocol):
    def mentions(self, scope: RunScope) -> list[Mention]: ...
    def publish(
        self, scope: RunScope, groups: list[Grouping], settings: EntitySettings
    ) -> None: ...


class Spellings(Protocol):
    def pairs(self, keys: set[str]) -> Iterable[tuple[str, str]]: ...
