"""Tier: Cross-cutting · Typed inputs and outputs for one conversation, including split calls."""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

Text = Annotated[str, Field(min_length=1, pattern=r"\S")]
Strength = Literal["explicit", "behavioural", "weak"]
Side = Literal["a", "b", "all"]


class Document(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class CatalogOption(Document):
    id: Text
    label: Text
    description: Text
    examples: list[Text] = Field(min_length=1, max_length=3)


class Catalog(Document):
    relation_to_unit: list[CatalogOption]
    unit: list[CatalogOption]
    function: list[CatalogOption]
    level: list[CatalogOption]
    topic: list[CatalogOption]
    dialogue_act: list[CatalogOption]


class Conversation(Document):
    conversation_id: str
    pair_id: str
    position: int
    batch_date: date
    rendered: str
    tags: dict[str, str]
    account_a: str
    account_b: str
    source: str


class Citation(Document):
    msg_id: Text
    quote: Text


class Claim(Document):
    type: Text
    subject: Text
    object: Text | None = None
    value: Text
    strength: Strength
    evidence: list[Citation] = Field(min_length=1, max_length=3)
    note: str | None = None
    proposal: Text | None = None


class Identity(Claim):
    type: Literal["name", "nickname", "self_introduction", "addressed_as"]


class Hierarchy(Claim):
    type: Literal[
        "reports_to", "manages", "approves", "assigns_work", "escalates_to", "asks_permission_from"
    ]
    object: Text


class Mention(Claim):
    type: Literal["mention"]
    unit_hint: str | None = None
    function_hint: str | None = None
    level_hint: str | None = None
    addressee: Side
    note: Text


class DialogueAct(Document):
    msg_id: Text
    act: Text
    addressee: Side
    confidence: float = Field(ge=0, le=1)
    first_label: Text
    proposal: Text | None = None


class Extraction(Document):
    identity: list[Identity]
    function_and_level: list[Claim]
    hierarchy: list[Hierarchy]
    relation_to_unit: list[Claim]
    work: list[Claim]
    mentions: list[Mention]
    dialogue_acts: list[DialogueAct]


class Batch(Document):
    conversation: Conversation
    output: Extraction
    prompt_version: str
    trace_id: str | None
