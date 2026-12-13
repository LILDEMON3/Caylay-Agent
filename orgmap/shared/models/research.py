"""Tier: Shared · Stage 7 tool contracts for HTTP, agent schemas and stored decisions."""

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from orgmap.shared.agent_config.prompts.context import DEFAULT_SUMMARY
from orgmap.shared.inference_constants import MAX_JOB_TOOLS, MAX_REFERENCES

type EvidenceSet = Literal[
    "claims",
    "raw_claims",
    "findings",
    "verdicts",
    "work",
    "entities",
    "people",
    "mentions",
    "candidates",
    "investigations",
    "segments",
    "conversations",
    "acts",
    "tools",
    "calls",
    "edges",
    "communities",
    "metrics",
]

type Text = Annotated[str, Field(min_length=1, max_length=2000, pattern=r"\S")]
type Identifier = Annotated[str, Field(min_length=1, max_length=256, pattern=r"\S")]
type Confidence = Literal["low", "medium", "high"]
type Data = dict[str, Any]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Result(BaseModel):
    rows: list[Data] = Field(default_factory=list)
    details: Data = Field(default_factory=dict)


class Person(Input):
    person_id: Identifier


class Cluster(Input):
    cluster: Identifier


class Quote(Input):
    msg_id: Identifier
    quote: Text


class Evidence(Input):
    evidence: list[Quote] = Field(min_length=1, max_length=5)
    reasoning: Text


class Decision(Evidence):
    confidence: Confidence
    value: Identifier
    alternatives: list[Identifier] = Field(default_factory=list, max_length=5)


class Verdict(Decision):
    item_id: Identifier


class Resolution(Evidence, Cluster):
    decision: Literal["link_to_account", "merge_with_cluster", "new_shadow_person", "split"]
    target: Identifier | None = None
    mention_ids: list[Identifier] = Field(default_factory=list, max_length=100)


class Merge(Evidence):
    a: Identifier
    b: Identifier


class Split(Evidence, Person):
    account_id: Identifier


class Mentions(Input):
    person_id: Identifier | None = None
    cluster: Identifier | None = None
    offset: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def one_target(self) -> "Mentions":
        if (self.person_id is None) == (self.cluster is None):
            raise ValueError("Choose a person or a cluster")
        return self


class Transcript(Input):
    pair: tuple[Identifier, Identifier] | None = None
    session_ids: list[Identifier] | None = Field(default=None, min_length=1, max_length=20)
    offset: int = Field(default=0, ge=0)
    token_cap: int = Field(default=4000, ge=128, le=16000)

    @model_validator(mode="after")
    def one_target(self) -> "Transcript":
        if (self.pair is None) == (self.session_ids is None):
            raise ValueError("Choose a pair or session IDs")
        return self


class Search(Input):
    text: Identifier
    offset: int = Field(default=0, ge=0)


class SQL(Input):
    sql: Text


class Candidate(Input):
    account_or_person: Identifier


class Finding(Input):
    person_id: Identifier | None = None
    kind: Literal["question", "answer", "observation", "hypothesis", "conflict"]
    body: Text
    reply_to: Identifier | None = None


class Filters(Input):
    person_id: Identifier | None = None
    kind: Identifier | None = None
    offset: int = Field(default=0, ge=0)


class Batch(Input):
    n: int = Field(default=1, ge=1, le=25)
    question: Identifier | None = None


class Item(Input):
    item_id: Identifier


class Unresolved(Item):
    reason: Text
    what_would_resolve: Text


class Proposal(Input):
    account_ids: list[Identifier] = Field(min_length=1, max_length=100)
    reasons: list[Text] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def paired(self) -> "Proposal":
        if len(self.account_ids) != len(self.reasons):
            raise ValueError("Explain each account separately")
        return self


type Specialty = Literal[
    "custom",
    "summary",
    "name",
    "account",
    "mention",
    "community",
    "transcript",
    "counterevidence",
    "graph",
    "manager",
]


class Investigation(Input):
    specialty: Specialty = "custom"
    focus: Identifier = Field(description="A specific account, person, cluster, pair or session ID")
    question: Text = Field(
        description="Give the helper your own task and desired outcome without transcript dumps"
    )
    tools: list[Identifier] = Field(
        default_factory=list,
        max_length=MAX_JOB_TOOLS,
        description="Optional subset of permitted read tools. Custom tasks default to evidence search.",
    )


class Summarize(Input):
    conversation_id: Identifier
    question: Text = Field(
        default=DEFAULT_SUMMARY, description="Which aspects should the summary cover?"
    )


class Investigations(Input):
    jobs: list[Investigation] = Field(max_length=64)


class References(Input):
    claim_ids: list[Identifier] = Field(default_factory=list, max_length=MAX_REFERENCES)
    msg_ids: list[Identifier] = Field(default_factory=list, max_length=MAX_REFERENCES)


class Report(Input):
    hypothesis: Text
    confidence: Confidence
    summary: Text
    supporting_claim_ids: list[Identifier] = Field(max_length=MAX_REFERENCES)
    contradicting_claim_ids: list[Identifier] = Field(max_length=MAX_REFERENCES)
    evidence_msg_ids: list[Identifier] = Field(max_length=MAX_REFERENCES)
