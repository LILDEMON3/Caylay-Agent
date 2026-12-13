"""Tier: DAL · Separate run-local SQL analytics from published edge snapshots."""

from typing import Protocol

from orgmap.shared.models.graph import GraphJob, GraphQuery, GraphResult, GraphSettings, Snapshot
from orgmap.shared.models.scope import RunScope


class GraphStorage(Protocol):
    def aggregate(self, scope: RunScope, job: GraphJob, settings: GraphSettings) -> None: ...

    def revision(self, scope: RunScope) -> str: ...

    def snapshot(
        self, scope: RunScope, query: GraphQuery, settings: GraphSettings, key: str
    ) -> Snapshot: ...

    def publish(self, scope: RunScope, key: str, edge_hash: str, revision: str) -> None: ...

    def cached(self, scope: RunScope, key: str) -> GraphResult | None: ...

    def cache(self, scope: RunScope, key: str, revision: str, result: GraphResult) -> None: ...

    def communities(self, scope: RunScope, revision: str, groups: dict[str, int]) -> None: ...
