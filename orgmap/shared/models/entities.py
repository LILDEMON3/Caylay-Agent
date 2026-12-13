"""Tier: Cross-cutting · These hypotheses carry no final account or person assignment."""

from pydantic import BaseModel


class Mention(BaseModel):
    mention_id: str
    surface_text: str
    unit_hint: str | None
    function_hint: str | None
    level_hint: str | None


class Grouping(BaseModel):
    mention_id: str
    cluster_id: str
    surface_key: str
    cluster_key: str
