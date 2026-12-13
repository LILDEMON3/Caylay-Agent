"""Tier: BL · Expose snapshot-aware ratings and company agreement to API and learning."""

from itertools import combinations
from uuid import UUID

from orgmap.bl.feedback import constants as c
from orgmap.bl.feedback.judgments import interpret
from orgmap.bl.feedback.scoring import compare, rated_facts, ratio, score
from orgmap.bl.feedback.versions import ReviewError, ReviewSettings, VersionService, difference
from orgmap.dal.interfaces.feedback import Reviews
from orgmap.dal.interfaces.results import ResultStore
from orgmap.shared.models.feedback import Agreement, Rating, Review, Score
from orgmap.shared.models.scope import OrganizationScope, RunScope

__all__ = [
    "Feedback",
    "ReviewError",
    "ReviewSettings",
    "VersionService",
    "rated_facts",
    "score",
    "difference",
]


class Feedback:
    def __init__(self, reviews: Reviews, results: ResultStore, settings: ReviewSettings) -> None:
        self.reviews = reviews
        self.results = results
        self.settings = settings

    def rubric(self) -> dict[str, dict[str, str]]:
        return {key: {**choices, c.ABSTAIN: c.ABSTAIN_EXAMPLE} for key, choices in c.RUBRIC.items()}

    def record(self, scope: RunScope, vote: Review, rater: str) -> Rating:
        snapshot = self.results.load(scope, vote.snapshot_id)
        if snapshot is None:
            raise ReviewError("Select a published revision for this run")
        facts = interpret(snapshot, vote)
        return self.reviews.record(
            scope, Rating(run_id=scope.run_id, rater=rater, **vote.model_dump(), facts=facts)
        )

    def ratings(self, scope: RunScope) -> list[Rating]:
        return self.reviews.ratings(scope)

    def score(self, scope: RunScope, reference: UUID | None = None) -> Score:
        snapshot = self.results.load(scope)
        if snapshot is None:
            raise ReviewError("Publish this run before scoring")
        source = scope.model_copy(update={"run_id": reference}) if reference else scope
        votes = self.reviews.ratings(source)
        if reference is None:
            votes = [v for v in votes if v.snapshot_id == snapshot.tree.snapshot_id]
        facts = rated_facts(votes)
        if reference:
            facts = compare(facts, snapshot)
        return score(facts, self.settings.calibration_target, snapshot)

    def agreement(self, scope: OrganizationScope) -> Agreement:
        groups = self.reviews.paired(scope)
        pairs = [a == b for labels in groups for a, b in combinations(labels, 2)]
        return Agreement(
            paired_nodes=len(groups), pairs=len(pairs), agreement=ratio(sum(pairs), len(pairs))
        )
