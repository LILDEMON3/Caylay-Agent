"""Tier: BL · Phase 5 · Separate source attribution from semantic strength and model support."""

import hashlib
import json
from collections.abc import Callable
from functools import cache

import structlog

from orgmap.bl.verification.align import align_quote
from orgmap.bl.verification.constants import RANK
from orgmap.dal.interfaces.llm import LLMClient
from orgmap.dal.interfaces.verification import VerificationStore
from orgmap.shared.agent_config.prompts.verification import CHECKER_PROMPT
from orgmap.shared.llm_config import ModelSettings
from orgmap.shared.logging import log_context
from orgmap.shared.models.scope import RunScope
from orgmap.shared.models.verification import (
    AlignedQuote,
    Assessment,
    Check,
    Grade,
    RawClaim,
    SourceSegment,
    Support,
)

__all__ = ["align_quote", "Checker", "Verification"]


class Checker:
    def __init__(self, client: LLMClient) -> None:
        self.client = client

    def check(self, scope: RunScope, claim: dict) -> Support:
        return self.client.complete(
            scope,
            role="checker",
            purpose="independent_check",
            prompt_version=hashlib.sha256(CHECKER_PROMPT.encode()).hexdigest(),
            system=CHECKER_PROMPT,
            content=json.dumps(claim, sort_keys=True),
            output=Check,
        ).support


def _grade(claim: RawClaim, speakers: list[str | None]) -> Grade:
    if not all(speakers):
        return "unknown_speaker"
    if claim.strength == "behavioural":
        return "observed"
    if claim.section != "mentions" and all(account == claim.subject for account in speakers):
        return "self"
    return "third_party"


class Verification:
    def __init__(self, store: VerificationStore, checker: Checker, settings: ModelSettings) -> None:
        self.store = store
        self.checker = checker
        self.settings = settings

    def metrics(self, scope: RunScope) -> list[dict]:
        return self.store.metrics(scope)

    def run(self, scope: RunScope, payload: dict) -> None:
        self.store.begin(scope)
        for conversation_id in self.store.conversations(scope):
            with log_context(scope, stage="verify", conversation_id=conversation_id):
                self._conversation(scope, conversation_id)
        self.store.publish(scope)

    def _conversation(self, scope: RunScope, conversation_id: str) -> None:
        local = self.store.segments(scope, conversation_id, False)
        by_id = {segment.msg_id: segment for segment in local}

        @cache
        def timeline() -> list[SourceSegment]:
            rows = self.store.segments(scope, conversation_id, True)
            by_id.update({segment.msg_id: segment for segment in rows})
            return rows

        results = []
        for claim in self.store.claims(scope, conversation_id):
            evidence = self._align(claim, local, timeline)
            speakers = [by_id[row.msg_id].speaker_account for row in evidence]
            result = self._assess(scope, claim, evidence, speakers)
            results.append(result)
            structlog.get_logger().info("claim_checked", outcome=result.reject_reason or "verified")
        self.store.save(scope, results)

    def _align(
        self,
        claim: RawClaim,
        local: list[SourceSegment],
        timeline: Callable[[], list[SourceSegment]],
    ) -> list[AlignedQuote]:
        threshold = self.settings.source_thresholds.get(claim.source, self.settings.fuzzy_threshold)
        matches = []
        for citation in claim.evidence:
            if not any(row.msg_id == citation.msg_id for row in local):
                return []
            match = align_quote(local, citation.msg_id, citation.quote, threshold)
            if not match or match.match == "fuzzy":
                match = align_quote(timeline(), citation.msg_id, citation.quote, threshold)
            if not match:
                return []
            matches.append(match)
        return matches

    def _assess(
        self,
        scope: RunScope,
        claim: RawClaim,
        evidence: list[AlignedQuote],
        speakers: list[str | None],
    ) -> Assessment:
        result = Assessment(
            claim_id=claim.claim_id,
            grade=_grade(claim, speakers) if evidence else "unknown_speaker",
            strength=claim.strength,
            evidence=evidence,
        )
        if not evidence:
            result.reject_reason = "quote_not_found"
            return result
        if result.grade == "unknown_speaker":
            result.strength = "weak"
        if claim.section in {"hierarchy", "relation_to_unit"}:
            # A single directed or membership clue may later be the only surviving support.
            payload = claim.model_dump(exclude={"evidence", "strength", "source", "claim_id"})
            payload["evidence"] = [
                {"speaker": speaker, "quote": item.quote}
                for speaker, item in zip(speakers, evidence, strict=True)
            ]
            support = self.checker.check(scope, payload)
            result.checker_result = support
            if support == "not_supported":
                result.reject_reason = support
                result.evidence = []
            elif RANK[support] < RANK[result.strength]:
                result.strength = support
        return result
