"""Tier: BL · Give conflicts one bounded review and edit durable results without model calls."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import structlog

from orgmap.bl.assembly.aliases import canonicalize
from orgmap.bl.assembly.constants import CHART_BATCH as CHART_BATCH
from orgmap.bl.assembly.plan import ChartEvidence as ChartEvidence
from orgmap.bl.assembly.plan import InvalidChart as InvalidChart
from orgmap.bl.assembly.tree import Policy, assemble
from orgmap.bl.feedback.service import VersionService
from orgmap.dal.interfaces.results import ResearchReader, ResultStore
from orgmap.shared.constants import EVIDENCE_PAGE_SIZE
from orgmap.shared.models.extraction import Catalog
from orgmap.shared.models.results import Correction, Decision, MentionPage, Snapshot, Tree
from orgmap.shared.models.scope import RunScope


class ResultMissing(Exception):
    """The run has no published result yet."""


class StaleSnapshot(Exception):
    """The caller must inspect intervening corrections."""


class LegacySnapshot(Exception):
    """The original run predates orchestrator placements."""


class InvalidCorrection(Exception):
    """The proposed change has no linked person or verified evidence."""


class Results:
    def __init__(self, store: ResultStore, versions: VersionService) -> None:
        self.store = store
        self.versions = versions

    def current(self, scope: RunScope, snapshot_id: UUID | None = None) -> Snapshot:
        snapshot = self.store.load(scope, snapshot_id)
        if snapshot is None:
            raise ResultMissing
        # Earlier revisions predate chart badges. Reuse their own cards and avoid
        # querying workspaces that may already have expired.
        tree = snapshot.tree
        for group in (
            tree.nodes,
            tree.above,
            tree.external,
            tree.service,
            *tree.other_units.values(),
        ):
            for person in group:
                if "confidence" not in person.model_fields_set:
                    card = snapshot.cards.get(person.id)
                    relation = card.facts.get("relation_to_unit") if card else None
                    person.confidence = relation.confidence if relation else None
                    person.shadow = person.id.startswith("shadow:")
        return snapshot

    def mentions(
        self, scope: RunScope, snapshot_id: UUID | None, term: str, offset: int
    ) -> MentionPage:
        page = self.store.mentions(scope, snapshot_id, term, offset, EVIDENCE_PAGE_SIZE)
        if page is None:
            raise ResultMissing
        return page

    def vocabulary(self, scope: RunScope) -> Catalog | None:
        body = self.versions.pinned(scope, "catalog", "organization")
        return Catalog.model_validate_json(body) if body else None

    def correct(self, scope: RunScope, change: Correction) -> Tree:
        previous = self.current(scope)
        if previous.tree.snapshot_id != change.snapshot_id:
            raise StaleSnapshot
        if previous.inputs.chart is None:
            raise LegacySnapshot
        if change.person_id not in previous.cards:
            raise InvalidCorrection
        if change.question == "manager" and (
            change.value not in previous.cards or change.value == change.person_id
        ):
            raise InvalidCorrection
        if change.question not in {"identity", "manager"}:
            body = self.versions.pinned(scope, "catalog", "organization")
            key = "topic" if change.question == "works_on" else change.question
            if not body or change.value not in {
                o.id for o in getattr(Catalog.model_validate_json(body), key)
            }:
                raise InvalidCorrection
        citations = {
            e.evidence_id: e
            for c in previous.cards.values()
            for d in c.facts.values()
            for e in d.evidence
        }
        if set(change.evidence_ids) - citations.keys():
            raise InvalidCorrection
        previous.inputs.decisions.append(
            Decision(
                verdict_id=str(uuid4()),
                person_id=change.person_id,
                question=change.question,
                value=change.value,
                reasoning=change.reasoning,
                created_at=datetime.now(UTC),
                source="human",
                confidence="high",
                evidence=[citations[k] for k in dict.fromkeys(change.evidence_ids)],
            )
        )
        try:
            result = assemble(scope, previous.inputs, Policy.model_validate(previous.method_params))
        except InvalidChart as exc:
            raise InvalidCorrection from exc
        if not self.store.publish(scope, change.snapshot_id, result):
            raise StaleSnapshot
        structlog.get_logger().info("correction.published", outcome="success")
        return result.tree


class Assembly:
    def __init__(
        self,
        reader: ResearchReader,
        store: ResultStore,
        policy: Policy,
        review: Callable[[RunScope, dict[str, Any]], None],
    ) -> None:
        self.reader = reader
        self.store = store
        self.policy = policy
        self.review = review

    def run(self, scope: RunScope, payload: dict[str, Any]) -> None:
        prior = self.store.load(scope)
        edits = [d for d in prior.inputs.decisions if d.source == "human"] if prior else []
        expected = prior.tree.snapshot_id if prior else None
        for attempt in range(2):
            inputs = self.reader.read(scope)
            inputs.seed_rounds.update(dict.fromkeys(payload.get("seeds", []), 0))
            inputs.decisions.extend(edits)
            canonicalize(inputs)
            result = assemble(scope, inputs, self.policy)
            flags = [f for f in result.flags if f.reason != "unresolved"]
            if attempt or not flags or not self.reader.request_review(scope, flags):
                break
            structlog.get_logger().info("assembly.conflict_review", attempt=1)
            self.review(scope, payload)
        result.inputs.organization_name = self.store.organization_name(scope)
        if not self.store.publish(scope, expected, result):
            raise StaleSnapshot
