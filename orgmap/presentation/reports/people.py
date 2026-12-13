"""Tier: Presentation · Match original input IDs, pinned labels and saved placements."""

from collections import defaultdict
from dataclasses import dataclass

from orgmap.shared.models.results import Card, Snapshot

from .constants import UNKNOWN


@dataclass(frozen=True)
class Person:
    card: Card
    accounts: list[str]
    values: dict[str, str]
    parent: str | None
    explanation: str | None

    @property
    def name(self) -> str:
        return self.values.get("identity", UNKNOWN)

    @property
    def identifier(self) -> str:
        return ", ".join(self.accounts) or self.card.person_id

    @property
    def title(self) -> str:
        return f"{self.name} ({self.identifier})"


def people(snapshot: Snapshot) -> dict[str, Person]:
    accounts: dict[str, list[str]] = defaultdict(list)
    for account, person in sorted(snapshot.inputs.accounts.items()):
        accounts[person].append(account)
    tree = snapshot.tree
    parents = {
        node.id: node.parentId
        for group in (
            tree.nodes,
            tree.above,
            tree.service,
            tree.external,
            *tree.other_units.values(),
        )
        for node in group
    }
    chart = snapshot.inputs.chart
    labels = chart.labels if chart else {}
    explanations = {p.person_id: p.explanation for p in chart.placements} if chart else {}
    return {
        key: Person(
            card,
            accounts[key],
            {q: labels.get(q, {}).get(d.value, d.value) for q, d in card.facts.items()},
            parents.get(key),
            explanations.get(key),
        )
        for key, card in sorted(snapshot.cards.items())
    }
