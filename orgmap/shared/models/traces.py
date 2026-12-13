"""Tier: Shared · Return timing and resource use, never provider inputs or outputs."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class Operation(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    parent_span_id: str | None = None
    type: str | None = None
    start_time: datetime
    duration: float | None = None
    usage: dict[str, int] | None = None
    total_estimated_cost: float | None = None


class TracePage(BaseModel):
    items: list[Operation]
    next_page: int | None
    root: Operation | None = None
