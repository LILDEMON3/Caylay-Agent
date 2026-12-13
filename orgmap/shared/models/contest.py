"""Tier: Shared · Constrain each independent step of manager adjudication."""

from typing import Annotated, Literal

from pydantic import Field

from .research import Identifier, Input, Quote, Text

type Score = Annotated[float, Field(ge=0, le=1)]


class Argument(Input):
    signal: Literal["explicit", "approval", "assignment", "starter", "rank", "hearsay"]
    argument: Text
    evidence: list[Quote] = Field(min_length=1, max_length=2)


class Advocacy(Input):
    arguments: list[Argument] = Field(max_length=3)


class Rebuttal(Input):
    rebuttal: Text
    validity: Score
    grounding: Score
    rebuttal_validity: Score
    rebuttal_grounding: Score


class Pair(Input):
    winner: Identifier | None
    reason: Text


class Critique(Input):
    supported: Literal["low", "medium", "high", "none"]
    reasoning: Text
