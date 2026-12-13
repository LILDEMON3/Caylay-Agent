"""Tier: BL · Stage 7 admits only typed judgments with complete aligned evidence."""

import json

from orgmap.bl.extraction.service import default_catalog
from orgmap.dal.interfaces.research import ResearchSession, Versions
from orgmap.shared.models.contest import Critique
from orgmap.shared.models.extraction import Catalog
from orgmap.shared.models.research import Data, Decision, Result, Verdict
from orgmap.shared.models.scope import RunScope
from orgmap.shared.research_config import ResearchPolicy

from .constants import ENTITY_QUESTIONS, QUALITY
from .contest import Review
from .evidence import ResearchError, align, held, require_person


def catalog(versions: Versions, scope: RunScope) -> Catalog:
    content = versions.pinned(scope, "catalog", "organization")
    if content is not None:
        return Catalog.model_validate_json(content)
    result = default_catalog()
    versions.pin_default(scope, "catalog", "organization", result.model_dump_json())
    return result


def validate(
    tx: ResearchSession,
    person: str,
    question: str,
    request: Decision,
    options: Catalog,
    policy: ResearchPolicy,
) -> list[Data]:
    require_person(tx, person)
    values = [request.value, *request.alternatives]
    if question in ENTITY_QUESTIONS:
        for target in values:
            if target == person:
                raise ResearchError("Self reporting cannot form a hierarchy")
            require_person(tx, target)
    elif question == "identity":
        pass  # A name is open vocabulary. The person it names must already exist.
    else:
        kind = "topic" if question == "works_on" else question
        if kind not in ("topic", "relation_to_unit", "unit", "function", "level"):
            raise ResearchError("Use resolve_entity for mention items")
        if set(values) - {o.id for o in getattr(options, kind)}:
            raise ResearchError(f"Invalid catalog ID for {kind}")
    return align(tx, request.evidence, policy.fuzzy)


def submit(
    review: Review,
    scope: RunScope,
    actor: str,
    request: Verdict,
    trace: str | None,
    policy: ResearchPolicy,
) -> Result:
    options = catalog(review.versions, scope)
    with review.store.transaction(scope) as tx:
        row = held(tx, actor, request.item_id)
        person, question = row["person_id"], row["question"]
        quotes = validate(tx, person, question, request, options, policy)
        managers = tx.rows("managers", person=person) if question == "manager" else []
        claims = tx.rows("claims", person=person) if managers else []
    # Never hold a workspace lock while a remote model is thinking.
    contest = None
    close = len(managers) > 1 and managers[1]["support"] >= managers[0]["support"] * (
        1 - policy.contest_margin
    )
    if question == "manager" and (close or request.confidence == "low"):
        candidates = list(
            dict.fromkeys([request.value, *[m["manager"] for m in managers], *request.alternatives])
        )[:3]
        contest = review.contest(
            scope, person, candidates, dict(claims=claims, quotes=quotes), policy
        )
    with review.store.transaction(scope) as tx:
        held(tx, actor, request.item_id)
        quotes = validate(tx, person, question, request, options, policy)
        return record(tx, actor, person, question, request, quotes, contest, trace)


def record(
    tx: ResearchSession,
    actor: str,
    person: str,
    question: str,
    request: Verdict,
    quotes: list[Data],
    contest: Data | None,
    trace: str | None,
) -> Result:
    disputed = contest is not None and (
        contest["winner"] != request.value
        or (request.confidence == "high" and not contest["high_supported"])
    )
    state = "contested" if disputed else "pending"
    verdict = tx.rows(
        "save",
        person=person,
        question=question,
        value=request.value,
        confidence=request.confidence,
        reasoning=request.reasoning,
        evidence=json.dumps(quotes),
        alternatives=json.dumps(request.alternatives),
        trace=trace,
        item=request.item_id,
        state=state,
        checker=None,
    )[0]["verdict_id"]
    if contest is not None:
        tx.write(
            "post",
            actor=actor,
            person=person,
            kind="contest",
            body=json.dumps(contest),
            verdict=verdict,
            reply=None,
        )
    if not disputed:
        tx.write("finish", state="closed", item=request.item_id, detail=None)
    return Result(
        details=dict(
            verdict_id=verdict,
            status=state,
            contest=contest,
            next_action="Reconsider the contest or mark unresolved"
            if disputed
            else "Queued for critique",
        )
    )


def critique_next(review: Review, scope: RunScope) -> bool:
    with review.store.transaction(scope) as tx:
        pending = tx.rows("pending")
    if not pending:
        return False
    row = pending[0]
    # Keep the first model's rationale and confidence out of the independent review.
    check = {k: row[k] for k in ("person_id", "question", "value", "evidence")}
    result = review.ask(scope, "critique", check, Critique)
    state = "flagged" if result.supported == "none" else "accepted"
    confidence = row["confidence"]
    if result.supported != "none":
        confidence = min(confidence, result.supported, key=QUALITY.index)
    with review.store.transaction(scope) as tx:
        changed = tx.rows(
            "review",
            state=state,
            checker=result.model_dump_json(),
            verdict=row["verdict_id"],
            confidence=confidence,
        )
        if changed:
            tx.write(
                "post",
                actor="checker",
                person=row["person_id"],
                kind=state,
                body=result.model_dump_json(),
                verdict=row["verdict_id"],
                reply=None,
            )
            if state == "accepted" and row["question"] == "identity":
                tx.write("name", person=row["person_id"], value=row["value"])
    return True
