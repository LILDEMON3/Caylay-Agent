"""Tier: Cross-cutting · Preserve the exact evidence used to build a published tree."""

from datetime import datetime
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

from orgmap.shared.constants import NON_WHITESPACE

type Confidence = Literal["low", "medium", "high"]


class Citation(BaseModel):
    msg_id: str
    quote: str = Field(min_length=1)
    start_char: int = Field(ge=0)
    end_char: int = Field(gt=0)
    match: str
    score: float
    evidence_id: str = ""
    href: str = ""
    conversation_id: str | None = None
    conversation_start: datetime | None = None
    start_offset_s: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    speaker_account: str | None = None


class MentionReference(Citation):
    mention_id: str
    surface_text: str


class MentionGroup(BaseModel):
    cluster_id: str
    person_id: str | None
    # Preserve the query round per original ID before canonicalization collapses it.
    account_rounds: dict[str, int | None] = {}
    references: list[MentionReference] = []
    reasoning: str | None = None
    evidence: list[Citation] = []


class MentionPage(BaseModel):
    snapshot_id: UUID
    recorded: bool
    rows: list[MentionGroup]


class Decision(BaseModel):
    verdict_id: str
    person_id: str
    question: str
    value: str
    reasoning: str
    confidence: Confidence
    source: Literal["agent", "human"]
    checker_result: str | None = None
    alternatives: list[str] = []
    evidence: list[Citation] = Field(min_length=1)
    trace_id: str | None = None
    created_at: datetime


class Correction(BaseModel):
    """Reuse a durable verified span, including when the conversation has expired."""

    model_config = ConfigDict(extra="forbid")
    snapshot_id: UUID
    person_id: str
    question: Literal[
        "identity", "relation_to_unit", "unit", "function", "level", "manager", "works_on"
    ]
    value: str = Field(pattern=NON_WHITESPACE)
    reasoning: str = Field(pattern=NON_WHITESPACE)
    evidence_ids: list[str] = Field(min_length=1)


class Flag(BaseModel):
    person_id: str
    question: str
    reason: str
    detail: str | None = None


class Placement(BaseModel):
    model_config = ConfigDict(extra="forbid")
    person_id: str
    manager_id: str | None
    verdict_id: str | None
    explanation: str = Field(pattern=NON_WHITESPACE, max_length=1000)


class ChartBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    placements: list[Placement]


class ChartPlan(ChartBatch):
    evidence_hash: str
    labels: dict[str, dict[str, str]] = {}


class AssemblyInput(BaseModel):
    # Defaults preserve the ability to open snapshots published before source enrichment.
    organization_name: str | None = None
    mentions: list[MentionGroup] | None = None
    chart: ChartPlan | None = None
    accounts: dict[str, str] = {}
    partial_people: set[str] = set()
    shadows: set[str] = set()
    aliases: dict[str, str] = {}
    decisions: list[Decision]
    seed_rounds: dict[str, int]
    unresolved: dict[str, list[str]] = {}


class Card(BaseModel):
    person_id: str
    facts: dict[str, Decision] = {}
    unresolved: list[str] = []


class Node(BaseModel):
    confidence: Confidence | None = None
    partial: bool = False
    shadow: bool = False
    id: str
    parentId: str | None = None
    fields: dict[str, str]
    links: list[str] = []


class Change(BaseModel):
    person_id: str
    verdict: Decision
    expansion_round: int | None


class Tree(BaseModel):
    snapshot_id: UUID = Field(default_factory=uuid4)
    nodes: list[Node] = []
    above: list[Node] = []
    other_units: dict[str, list[Node]] = {}
    service: list[Node] = []
    external: list[Node] = []
    removed_seeds: list[Change] = []
    added_members: list[Change] = []
    unresolved_seeds: list[str] = []


class Snapshot(BaseModel):
    inputs: AssemblyInput
    tree: Tree
    cards: dict[str, Card]
    flags: list[Flag]
    method_params: dict[str, float | int]
