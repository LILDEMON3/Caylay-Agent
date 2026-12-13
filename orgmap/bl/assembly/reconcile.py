"""Tier: BL · Preserve all verdicts and pick one current fact per person and question."""

from hashlib import sha256
from urllib.parse import quote

from orgmap.bl.assembly.constants import DOWNGRADE
from orgmap.shared.models.results import AssemblyInput, Card, Decision, Flag
from orgmap.shared.models.scope import RunScope


def link(scope: RunScope, decision: Decision) -> Decision:
    prefix = f"/api/v1/{quote(scope.organization_id, safe='')}/runs/{scope.run_id}/messages/"
    evidence = []
    for span in decision.evidence:
        digest = sha256(f"{span.msg_id}:{span.start_char}:{span.end_char}:{span.quote}".encode())
        href = f"{prefix}{quote(span.msg_id, safe='')}?env={scope.env}"
        evidence.append(span.model_copy(update={"href": href, "evidence_id": digest.hexdigest()}))
    updated = decision.model_copy(update={"evidence": evidence})
    if decision.checker_result in {"downgrade", "downgraded", "disagree"}:
        updated.confidence = DOWNGRADE[decision.confidence]  # type: ignore[assignment]
    return updated


def precedence(verdict: Decision) -> tuple[bool, float, str]:
    return verdict.source == "human", verdict.created_at.timestamp(), verdict.verdict_id


def reconcile(scope: RunScope, inputs: AssemblyInput, flags: list[Flag]) -> dict[str, Card]:
    people = (
        set(inputs.seed_rounds) | set(inputs.unresolved) | {v.person_id for v in inputs.decisions}
    )
    people.update(d.value for d in inputs.decisions if d.question in {"manager", "reports"})
    people.update(g.person_id for g in inputs.mentions or [] if g.person_id is not None)
    cards = {p: Card(person_id=p) for p in sorted(people)}
    for verdict in sorted(inputs.decisions, key=precedence):
        card = cards[verdict.person_id]
        old = card.facts.get(verdict.question)
        if (
            old
            and old.value != verdict.value
            and verdict.source == "agent"
            and old.created_at == verdict.created_at
        ):
            flags.append(
                Flag(
                    person_id=verdict.person_id,
                    question=verdict.question,
                    reason="contradictory_verdicts",
                )
            )
        card.facts[verdict.question] = link(scope, verdict)
    for p, card in cards.items():
        pending = set(inputs.unresolved.get(p, [])) | {"relation_to_unit"}
        card.unresolved = sorted(pending - card.facts.keys())
    return cards
