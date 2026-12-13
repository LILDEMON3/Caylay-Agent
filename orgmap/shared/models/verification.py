"""Tier: Cross-cutting · Source offsets count Python Unicode characters, end exclusive."""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from orgmap.shared.models.extraction import Citation, Strength

Support = Literal["explicit", "behavioural", "weak", "not_supported"]
Grade = Literal["self", "third_party", "observed", "unknown_speaker"]


class SourceSegment(BaseModel):
    msg_id: str
    text: str
    speaker_account: str | None = None
    conversation_id: str = ""


class AlignedQuote(BaseModel):
    msg_id: str
    quote: str
    start_char: int
    end_char: int
    match: Literal["exact", "relocated", "fuzzy"]
    score: float


class RawClaim(BaseModel):
    claim_id: str
    source: str
    section: str
    type: str
    subject: str
    object: str | None
    value: str
    strength: Strength
    evidence: list[Citation]
    note: str | None


class Check(BaseModel):
    model_config = ConfigDict(extra="forbid")
    support: Support


class Assessment(BaseModel):
    claim_id: str
    grade: Grade
    strength: Strength
    checker_result: Support | None = None
    reject_reason: str | None = None
    evidence: list[AlignedQuote]
