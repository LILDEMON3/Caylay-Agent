"""Tier: BL · Use DSPy to evolve instructions while production owns rendering and validation."""

import dspy  # type: ignore[import-untyped]

from orgmap.bl.feedback.service import score
from orgmap.bl.optimization.metric import judged
from orgmap.bl.optimization.programs import Program
from orgmap.bl.optimization.reflection import Reflect
from orgmap.shared.models.optimization import Example, Prediction


class Component(dspy.Module):
    def __init__(self, body: str) -> None:
        super().__init__()
        self.decide = dspy.Predict(dspy.Signature("case_id -> result", instructions=body))

    def forward(self, case_id: str) -> dspy.Prediction:
        return self.decide(case_id=case_id)


class ProductionAdapter:
    """Resolve opaque case IDs only inside this job, without sending DSPy-formatted prompts."""

    def __init__(self, program: Program, training: list[Example], target: float) -> None:
        self.program = program
        self.training = training
        self.target = target
        self.failure: Exception | None = None

    def __call__(
        self,
        lm: dspy.LM,
        lm_kwargs: dict,
        demos: list,
        signature: type[dspy.Signature],
        inputs: dict,
    ) -> list[dict[str, str]]:
        item = self.training[int(inputs["case_id"])]
        try:
            result = self.program(item, signature.instructions)
        except Exception as exc:
            # DSPy can convert example failures into scores. A provider failure
            # cannot count as an adverse judgment against one candidate.
            self.failure = exc
            raise
        return [{"result": result.model_dump_json()}]

    def metric(
        self,
        gold: dspy.Example,
        pred: dspy.Prediction,
        trace: object = None,
        pred_name: str | None = None,
        pred_trace: object = None,
    ) -> dspy.Prediction:
        item = self.training[int(gold.case_id)]
        result = Prediction.model_validate_json(pred.result)
        outcome = score([judged(item, result)], self.target)
        comments = [
            f"Question {item.fact.question}. Reviewed prediction correct={item.fact.correct}.",
            f"Candidate agreed with the review={bool(outcome.accuracy)}.",
            *item.feedback,
            result.note,
        ]
        return dspy.Prediction(score=outcome.accuracy, feedback="\n".join(filter(None, comments)))


def evolve(
    adapter: ProductionAdapter, reflect: Reflect, model: str, metric_calls: int, seed: int
) -> str | None:
    cases = [
        dspy.Example(case_id=str(i)).with_inputs("case_id") for i in range(len(adapter.training))
    ]
    optimizer = dspy.GEPA(
        metric=adapter.metric,
        gepa_kwargs={"stop_callbacks": lambda state: adapter.failure is not None},
        instruction_proposer=reflect,
        max_metric_calls=metric_calls,
        num_threads=1,
        seed=seed,
        track_stats=True,
        skip_perfect_score=False,
        use_merge=False,
        reflection_minibatch_size=min(3, len(cases)),
    )
    # Predict needs an LM identity. The adapter owns invocation and uses the scoped client.
    identity = dspy.LM(f"openai/{model}", cache=False, num_retries=0)
    with dspy.context(lm=identity, adapter=adapter, disable_history=True):
        best = optimizer.compile(
            Component(reflect.source.body),
            trainset=cases,
            valset=cases[: max(1, metric_calls // 4)],
        )
    if adapter.failure is not None:
        raise adapter.failure
    result = best.detailed_results
    ranked = sorted(
        zip(result.val_aggregate_scores, result.candidates, strict=True),
        key=lambda x: x[0],
        reverse=True,
    )
    for _, candidate in ranked:
        text = candidate.decide.signature.instructions
        if text in reflect.proposals:
            return text
    # GEPA can retain only its seed on the search set. Independently evaluate one
    # actual checked mutation on held-out identities even when that happens.
    return reflect.proposals[-1] if reflect.proposals else None
