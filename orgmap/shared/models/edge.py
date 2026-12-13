"""Tier: Cross-cutting · Share one edge contract across analytics engines."""

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat


class Edge(BaseModel):
    """Keep graph weights separate from observed call counts and durations."""

    model_config = ConfigDict(frozen=True, extra="forbid", str_min_length=1)
    src: str
    dst: str
    weight: FiniteFloat
    n: int = Field(ge=0)
    minutes: FiniteFloat = Field(ge=0)
