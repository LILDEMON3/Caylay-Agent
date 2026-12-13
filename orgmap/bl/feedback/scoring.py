"""Tier: BL · Score judged facts only. Missing denominators stay unknown."""

from collections import Counter

from orgmap.shared.models.feedback import RatedFact, Rating, Score
from orgmap.shared.models.results import Snapshot


def rated_facts(reviews: list[Rating]) -> list[RatedFact]:
    latest = {(r.snapshot_id, r.target_type, r.target_id, r.rater): r for r in reviews}
    return [fact for vote in latest.values() for fact in vote.facts]


def ratio(n: int, d: int) -> float | None:
    return n / d if d else None


def score(facts: list[RatedFact], target: float, snapshot: Snapshot | None = None) -> Score:
    counts: Counter[str] = Counter()
    correct: Counter[str] = Counter()
    for fact in facts:
        question = "membership" if fact.question == "relation_to_unit" else fact.question
        keys = [question]
        if fact.confidence == "high":
            keys.append("high")
        for key in keys:
            counts[key] += 1
            correct[key] += int(fact.correct)
    if snapshot:
        counts["unresolved"] = sum(len(card.unresolved) for card in snapshot.cards.values())
        counts["questions"] = counts["unresolved"] + sum(
            len(card.facts) for card in snapshot.cards.values()
        )

    def accuracy(key: str) -> float | None:
        return ratio(correct[key], counts[key])

    predicted = sum(f.question == "manager" and f.value is not None for f in facts)
    return Score(
        accuracy=ratio(sum(f.correct for f in facts), len(facts)),
        membership_accuracy=accuracy("membership"),
        manager_precision=ratio(correct["manager"], predicted),
        manager_recall=accuracy("manager"),
        department_accuracy=accuracy("unit"),
        quote_support=accuracy("quote"),
        unresolved_rate=ratio(counts["unresolved"], counts["questions"]),
        calibration=accuracy("high"),
        calibration_target=target,
        counts=dict(counts),
    )


def compare(facts: list[RatedFact], snapshot: Snapshot) -> list[RatedFact]:
    """Don't assume an unknown replacement is right merely because a wrong answer changed."""
    results = []
    for label in facts:
        card = snapshot.cards.get(label.person_id)
        if label.question == "membership":
            present = any(n.id == label.person_id for n in snapshot.tree.nodes)
            results.append(label.model_copy(update={"correct": present}))
            continue
        if label.question == "quote":
            if card and any(
                e.msg_id == label.msg_id and e.quote == label.quote
                for d in card.facts.values()
                for e in d.evidence
            ):
                results.append(label)
            continue
        current = card.facts.get(label.question) if card else None
        value = current.value if current else None
        if not label.correct and value != label.value:
            continue
        result = label.model_copy(
            update={
                "value": value,
                "correct": label.correct and value == label.value,
                "confidence": current.confidence if current else None,
            }
        )
        results.append(result)
    return results
