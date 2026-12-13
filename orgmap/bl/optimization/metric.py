"""Tier: BL · Measure the same labeled facts for reflection and the independent release gate."""

from orgmap.bl.feedback.service import score
from orgmap.bl.optimization.programs import Program
from orgmap.shared.models.feedback import RatedFact
from orgmap.shared.models.optimization import Example, Outcome, Prediction


def judged(item: Example, pred: Prediction) -> RatedFact:
    fact = item.fact
    match = pred.value == fact.value
    return fact.model_copy(
        update={
            "value": pred.value,
            "confidence": pred.confidence,
            "correct": pred.valid and (match == fact.correct),
        }
    )


def evaluate(program: Program, body: str, items: list[Example], target: float) -> Outcome:
    predictions = [program(item, body) for item in items]
    facts = [judged(item, pred) for item, pred in zip(items, predictions, strict=True)]
    metrics = score(facts, target)
    return Outcome(
        accuracy=metrics.accuracy or 0,
        calibration=metrics.calibration,
        quote_validity=sum(p.valid for p in predictions) / len(items),
        examples=len(items),
    )


def gate(baseline: Outcome, candidate: Outcome) -> str | None:
    if candidate.accuracy < baseline.accuracy:
        return "accuracy_regressed"
    if candidate.quote_validity < baseline.quote_validity or candidate.quote_validity == 0:
        return "quote_validity"
    if baseline.calibration is None or candidate.calibration is None:
        return "insufficient_high_confidence_facts"
    if candidate.calibration < baseline.calibration:
        return "calibration_regressed"
    return None
