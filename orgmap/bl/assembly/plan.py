"""Tier: BL · Give the orchestrator eligible sources and validate its choices without ranking them."""

import json
from graphlib import CycleError, TopologicalSorter
from hashlib import sha256

from orgmap.shared.models.results import AssemblyInput, Decision, Placement
from orgmap.shared.models.scope import RunScope

from .constants import CHART_PREVIEW
from .reconcile import link, precedence, reconcile


class InvalidChart(ValueError):
    """An incomplete or unsupported chart must be reviewed before publication."""


def acyclic(parents: dict[str, str | None]) -> None:
    try:
        TopologicalSorter({p: [m] for p, m in parents.items() if m is not None}).prepare()
    except CycleError as exc:
        raise InvalidChart(
            "Reporting cycle. Reconsider the disputed link or leave it unresolved."
        ) from exc


class ChartEvidence:
    def __init__(self, scope: RunScope, inputs: AssemblyInput) -> None:
        # Corrections overlay the pinned machine chart. They never become model evidence.
        original = inputs.model_copy(
            update={"decisions": [v for v in inputs.decisions if v.source == "agent"]}
        )
        self.cards = reconcile(scope, original, [])
        self.people = sorted(self.cards)
        self.options: dict[str, dict[str, tuple[str, Decision]]] = {p: {} for p in self.people}
        # Preserve competing accepted links. A single "reports" card slot cannot
        # represent every direct report, and recency alone must not select a manager.
        links = sorted(
            (d for d in original.decisions if d.question in {"manager", "reports"}),
            key=precedence,
        )
        for fact in links:
            person = fact.person_id
            report, manager = (
                (person, fact.value) if fact.question == "manager" else (fact.value, person)
            )
            if report in self.cards and manager in self.cards and report != manager:
                self.options[report][fact.verdict_id] = (manager, link(scope, fact))
        material = {
            "cards": {p: card.model_dump(mode="json") for p, card in self.cards.items()},
            "candidates": [d.model_dump(mode="json") for d in links],
        }
        self.digest = sha256(json.dumps(material, sort_keys=True).encode()).hexdigest()

    def describe(self, person: str) -> dict:
        facts = self.cards[person].facts
        return dict(
            person_id=person,
            facts={k: d.value for k, d in facts.items() if k not in {"manager", "reports"}},
            options=[
                dict(
                    manager_id=manager,
                    verdict_id=key,
                    confidence=d.confidence,
                    direction=d.question,
                    reasoning=d.reasoning[:CHART_PREVIEW],
                    quotes=[
                        dict(
                            msg_id=q.msg_id,
                            conversation_id=q.conversation_id,
                            speaker=q.speaker_account,
                            quote=q.quote[:CHART_PREVIEW],
                            shortened=len(q.quote) > CHART_PREVIEW,
                        )
                        for q in d.evidence
                    ],
                )
                for key, (manager, d) in self.options[person].items()
            ],
        )

    def validate(
        self, people: list[str], choices: list[Placement], prior: dict[str, str | None]
    ) -> None:
        if sorted(p.person_id for p in choices) != sorted(people):
            raise InvalidChart("Return exactly one placement for every requested ID")
        for row in choices:
            if row.manager_id is None and row.verdict_id is None:
                continue
            source = self.options[row.person_id].get(row.verdict_id or "")
            if not source or source[0] != row.manager_id:
                raise InvalidChart(
                    "Choose an accepted manager and verdict pair or set both to null"
                )
        # A new cycle must pass through a manager reachable from this batch.
        acyclic(prior | {p.person_id: p.manager_id for p in choices})

    def published(self, inputs: AssemblyInput) -> dict[str, Placement]:
        chart = inputs.chart
        if chart is None or chart.evidence_hash != self.digest:
            raise InvalidChart("Research must finalize the chart against the current evidence")
        self.validate(self.people, chart.placements, {})
        return {p.person_id: p for p in chart.placements}
