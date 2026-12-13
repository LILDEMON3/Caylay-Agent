"""Tier: DAL · Separate temporary research inputs from permanent results."""

from typing import Protocol
from uuid import UUID

from orgmap.shared.models.results import AssemblyInput, ChartPlan, Flag, Snapshot
from orgmap.shared.models.scope import RunScope


class ResearchReader(Protocol):
    def read(self, scope: RunScope) -> AssemblyInput: ...
    def save_chart(self, scope: RunScope, chart: ChartPlan) -> None: ...
    def request_review(self, scope: RunScope, flags: list[Flag]) -> bool: ...


class ResultStore(Protocol):
    def load(self, scope: RunScope, snapshot_id: UUID | None = None) -> Snapshot | None: ...
    def publish(self, scope: RunScope, expected: UUID | None, snapshot: Snapshot) -> bool: ...
