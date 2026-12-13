"""Tier: BL · Split by stable identities before GEPA sees any reviewer comments."""

from random import Random

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from orgmap.bl.feedback.service import Feedback, ReviewError, rated_facts
from orgmap.dal.interfaces.optimization import Examples
from orgmap.shared.models.optimization import Example, Optimize
from orgmap.shared.models.scope import RunScope


class Limits(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ORGMAP_OPTIMIZE_", frozen=True)
    max_calls: int = Field(default=100, gt=0)
    max_seconds: int = Field(default=3600, gt=0)
    metric_calls: int = Field(default=20, ge=4)
    holdout: float = Field(default=0.25, gt=0, lt=1)
    max_examples: int = Field(default=20, ge=2)


def examples(
    scope: RunScope, feedback: Feedback, reader: Examples, extractor: bool
) -> list[Example]:
    snapshot = feedback.results.load(scope)
    if snapshot is None:
        raise ReviewError("Missing published result")
    facts = rated_facts(
        [vote for vote in feedback.ratings(scope) if vote.snapshot_id == snapshot.tree.snapshot_id]
    )
    items = []
    for fact in facts:
        if not fact.msg_id or fact.question in {"quote", "reports", "membership"}:
            continue
        source = reader.identify(scope, fact.msg_id)
        if source is None:
            raise ReviewError("Source context expired")
        conversation_id, a, b = source
        related = {fact.person_id}
        if extractor:
            related.update((a, b))
        comments = [fact.comment] if fact.comment else []
        for quote in facts:
            if (
                quote.question == "quote"
                and quote.person_id == fact.person_id
                and quote.msg_id == fact.msg_id
            ):
                comments.append(f"Reviewer quote support={quote.correct}. {quote.comment}")
        items.append(
            Example(
                scope=scope,
                fact=fact,
                conversation_id=conversation_id,
                people=related,
                feedback=comments,
            )
        )
    return items


def split(
    scope: RunScope, request: Optimize, feedback: Feedback, reader: Examples, limits: Limits
) -> tuple[list[Example], list[Example]]:
    agreement = feedback.agreement(scope)
    settings = feedback.settings
    if (
        agreement.paired_nodes < settings.min_paired_nodes
        or agreement.agreement is None
        or agreement.agreement < settings.min_agreement
    ):
        raise ReviewError("Insufficient paired agreement")
    items = []
    for run_id in dict.fromkeys([scope.run_id, *request.additional_runs]):
        other = scope.model_copy(update={"run_id": run_id})
        items.extend(examples(other, feedback, reader, request.name == "extractor"))
    rng = Random(request.seed)
    rng.shuffle(items)
    # A changed previously wrong answer is not proof of correctness. Score the
    # release gate only on affirmative human labels with a known target value.
    people = sorted({item.fact.person_id for item in items if item.fact.correct})
    rng.shuffle(people)
    cutoff = max(1, round(len(people) * limits.holdout))
    ids = set(people[:cutoff])
    evaluation = [item for item in items if item.fact.person_id in ids and item.fact.correct][
        : limits.max_examples
    ]
    held = {p for item in evaluation for p in item.people}
    training = [item for item in items if item.people.isdisjoint(held | ids)][: limits.max_examples]
    if not training or not evaluation:
        raise ReviewError("Need disjoint rated people with live quoted evidence")
    return training, evaluation
