"""Tier: BL · Run the production extractor or dossier verdict gateway without publishing outputs."""

from collections.abc import Callable
from typing import Any

from orgmap.bl.extraction.service import Predictor
from orgmap.bl.feedback.service import ReviewError, VersionService
from orgmap.bl.verification.service import align_quote
from orgmap.dal.interfaces.optimization import Examples
from orgmap.shared.models.extraction import Catalog, Claim, Extraction
from orgmap.shared.models.optimization import Example, Prediction
from orgmap.shared.models.scope import RunScope

type Program = Callable[[Example, str], Prediction]
type Verdict = Callable[[RunScope, str, str, str, str, str], dict[str, Any]]


def verdict_program(verdict: Verdict, kind: str, name: str) -> Program:
    def evaluate(item: Example, body: str) -> Prediction:
        result = verdict(item.scope, item.fact.person_id, item.fact.question, kind, name, body)
        if result["status"] != "accepted":
            return Prediction(note=result["detail"])
        return Prediction(value=result["value"], confidence=result["confidence"], valid=True)

    return evaluate


def value_for(claim: Claim, item: Example) -> str | None:
    subject = item.fact.person_id
    question = item.fact.question
    if question == "manager":
        if claim.type == "reports_to" and claim.subject == subject:
            return claim.object
        if claim.type == "manages" and claim.object == subject:
            return claim.subject
    if claim.subject != subject:
        return None
    if question == "identity" and claim.type in {
        "name",
        "nickname",
        "self_introduction",
        "addressed_as",
    }:
        return claim.value
    expected = "topic" if question == "works_on" else question
    return claim.value if claim.type == expected else None


def extractor_program(predictor: Predictor, reader: Examples, versions: VersionService) -> Program:
    def evaluate(item: Example, body: str) -> Prediction:
        raw = versions.pinned(item.scope, "catalog", "organization")
        if not raw:
            raise ReviewError("No pinned catalog for this run")
        result = predictor.predict(
            item.scope, body, Catalog.model_validate_json(raw), item.conversation_id
        )
        segments = reader.segments(item.scope, item.conversation_id)
        for field in Extraction.model_fields:
            if field == "dialogue_acts":
                continue
            for claim in getattr(result, field):
                value = value_for(claim, item)
                if value is None:
                    continue
                if not all(
                    align_quote(segments, e.msg_id, e.quote, predictor.settings.fuzzy_threshold)
                    for e in claim.evidence
                ):
                    return Prediction(note="Quote rejected because the source span was not found")
                return Prediction(
                    value=value,
                    confidence={"explicit": "high", "behavioural": "medium", "weak": "low"}[
                        claim.strength
                    ],
                    valid=True,
                )
        return Prediction(note="No matching claim")

    return evaluate
