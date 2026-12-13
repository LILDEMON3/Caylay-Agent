"""Tier: BL · Interpret a label against the exact displayed fact, even after later edits."""

from orgmap.bl.feedback import constants as c
from orgmap.bl.feedback.versions import ReviewError
from orgmap.shared.models.feedback import RatedFact, Review
from orgmap.shared.models.results import Decision, Snapshot


def fact(decision: Decision, correct: bool, comment: str) -> RatedFact:
    citation = decision.evidence[0]
    return RatedFact(
        person_id=decision.person_id,
        question=decision.question,
        value=decision.value,
        confidence=decision.confidence,
        correct=correct,
        comment=comment,
        msg_id=citation.msg_id,
        quote=citation.quote,
    )


def interpret(snapshot: Snapshot, vote: Review) -> list[RatedFact]:
    if vote.label not in c.RUBRIC[vote.target_type] and vote.label != c.ABSTAIN:
        raise ReviewError("Choose an applicable label from the rubric")
    target = vote.target_id
    if vote.target_type == "missing_person":
        if any(n.id == target for n in snapshot.tree.nodes):
            raise ReviewError("This member is already in the tree")
        values = [
            RatedFact(
                person_id=target,
                question="membership",
                value="absent",
                confidence=None,
                correct=False,
                comment=vote.comment,
            )
        ]
    elif vote.target_type in {"node", "edge"}:
        values = _node(snapshot, vote)
    else:
        values = _evidence(snapshot, vote)
    if not values:
        raise ReviewError("No such rated fact in this snapshot")
    return [] if vote.label == c.ABSTAIN else values


def _node(snapshot: Snapshot, vote: Review) -> list[RatedFact]:
    person = vote.target_id
    card = snapshot.cards.get(person)
    if card is None:
        return []
    if vote.target_type == "edge":
        parent = next(
            (n.parentId for n in snapshot.tree.nodes + snapshot.tree.above if n.id == person), None
        )
        if parent is None:
            return []
        verdict = card.facts["manager"]
        result = fact(verdict, vote.label == "correct", vote.comment)
        if result.value != parent:
            result.value = parent
            result.confidence = "low"
        return [result]
    keys = {
        "wrong_department": "unit",
        "wrong_manager": "manager",
        "wrong_role": "function",
        "not_a_member": "relation_to_unit",
        "duplicate_person": "identity",
    }
    key = keys.get(vote.label)
    return [
        fact(d, vote.label == "correct", vote.comment)
        for q, d in card.facts.items()
        if key is None or q == key
    ]


def _evidence(snapshot: Snapshot, vote: Review) -> list[RatedFact]:
    for card in snapshot.cards.values():
        for d in card.facts.values():
            if vote.target_type == "verdict" and d.verdict_id == vote.target_id:
                return [fact(d, vote.label == "agree", vote.comment)]
            if vote.target_type == "quote":
                for span in d.evidence:
                    if span.evidence_id == vote.target_id:
                        result = fact(d, vote.label == "supports", vote.comment)
                        result.question = "quote"
                        result.msg_id = span.msg_id
                        result.quote = span.quote
                        result.confidence = None
                        return [result]
    return []
