"""Tier: BL · Stage 7 keeps model judgments separate from reproducible contest arithmetic."""

import json
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from hashlib import sha256
from itertools import combinations

from pydantic import BaseModel
from rapidfuzz.fuzz import ratio

from orgmap.dal.interfaces.llm import LLMClient
from orgmap.dal.interfaces.research import ResearchStore, Versions
from orgmap.shared.agent_config.prompts.review import PRIVACY, PROMPTS
from orgmap.shared.models.contest import Advocacy, Pair, Rebuttal
from orgmap.shared.models.research import Data
from orgmap.shared.models.scope import RunScope
from orgmap.shared.research_config import ResearchPolicy

from .constants import CONTEST_SIGNALS
from .evidence import ResearchError, align


class Review:
    def __init__(self, store: ResearchStore, versions: Versions, llm: LLMClient) -> None:
        self.store = store
        self.versions = versions
        self.llm = llm

    def ask[T: BaseModel](self, scope: RunScope, purpose: str, data: Data, output: type[T]) -> T:
        prompt = self.versions.pinned(scope, "prompt", purpose)
        if prompt is None:
            prompt = PROMPTS[purpose]
            self.versions.pin_default(scope, "prompt", purpose, prompt)
        system = prompt + PRIVACY
        return self.llm.complete(
            scope,
            role="researcher" if purpose == "advocate" else "checker",
            purpose=purpose,
            prompt_version=sha256(system.encode()).hexdigest(),
            system=system,
            content=json.dumps(data, default=str),
            output=output,
        )

    def contest(
        self,
        scope: RunScope,
        person: str,
        candidates: list[str],
        data: Data,
        policy: ResearchPolicy,
    ) -> Data:
        if not candidates:
            raise ResearchError("No manager candidates")
        # Independent advocates can work in parallel. Preserve stable order for cancellation.
        with ThreadPoolExecutor(
            max_workers=min(len(candidates), getattr(policy, "parallel_investigators", 1))
        ) as workers:
            tasks = [
                workers.submit(copy_context().run, self.case, scope, person, manager, data, policy)
                for manager in candidates
            ]
            arguments = [point for task in tasks for point in task.result()]
        cancel_duplicates(arguments, policy.similarity_threshold)
        return self.judge(scope, person, candidates, arguments, policy)

    def case(
        self, scope: RunScope, person: str, manager: str, data: Data, policy: ResearchPolicy
    ) -> list[Data]:
        arguments: list[Data] = []
        context = dict(report=person, manager=manager, evidence=data)
        case = self.ask(scope, "advocate", context, Advocacy)
        for argument in case.arguments:
            try:
                with self.store.transaction(scope) as tx:
                    evidence = align(tx, argument.evidence, policy.fuzzy)
            except ResearchError:
                arguments.append({"manager": manager, "rejected": "quote_not_found"})
                continue
            point: Data = dict(
                manager=manager,
                argument=argument.argument,
                evidence=evidence,
                signal=argument.signal,
            )
            review = self.ask(scope, "rebuttal", dict(report=person, point=point), Rebuttal)
            discount = review.rebuttal_grounding * review.rebuttal_validity
            score = review.validity * review.grounding * (1 - discount) * policy.argument_weight
            point.update(
                review=review.model_dump(),
                score=0 if discount >= policy.rebuttal_threshold else score,
            )
            arguments.append(point)
        return arguments

    def judge(
        self,
        scope: RunScope,
        person: str,
        candidates: list[str],
        arguments: list[Data],
        policy: ResearchPolicy,
    ) -> Data:
        scores = dict.fromkeys(candidates, 0.0)
        surviving = [a for a in arguments if a.get("score", 0) > 0]
        for point in surviving:
            scores[point["manager"]] += point["score"]
        comparisons = []
        for pair in combinations(candidates, 2):
            points = [a for a in surviving if a["manager"] in pair]
            if not points:
                continue
            result = self.ask(
                scope, "judge", dict(report=person, pair=pair, arguments=points), Pair
            )
            if result.winner:
                if result.winner not in {p["manager"] for p in points}:
                    raise ResearchError("Pairwise judge returned an unsupported manager")
                scores[result.winner] += policy.pair_weight
            comparisons.append(dict(pair=pair, **result.model_dump()))
        best = sorted(scores.items(), key=lambda item: item[1], reverse=True)[:2]
        winner = best[0][0] if len(best) == 2 and best[0][1] > best[1][1] else None
        strong = any(a["signal"] in CONTEST_SIGNALS and a["manager"] == winner for a in surviving)
        return dict(
            winner=winner,
            high_supported=strong,
            scores=dict(scores),
            arguments=arguments,
            pairs=comparisons,
        )


def cancel_duplicates(arguments: list[Data], threshold: float) -> None:
    active = [p for p in arguments if p.get("score", 0) > 0]
    for a, b in combinations(active, 2):
        if (
            a["manager"] != b["manager"]
            and ratio(a["argument"].casefold(), b["argument"].casefold()) >= 100 * threshold
        ):
            a["score"] = b["score"] = 0
            a["cancelled"] = b["cancelled"] = True
