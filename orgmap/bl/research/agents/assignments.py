"""Tier: BL · Commit assignments before model work and publish only under a live parent lease."""

import json
from hashlib import sha256

from orgmap.shared.models.research import Data, Investigation, Report

from ..evidence import ResearchError, held
from .constants import CUSTOM_TOOLS, READ_TOOLS
from .middleware.guard import Budget


def identity(item: str, job: Investigation, grants: set[str]) -> str:
    question = " ".join(job.question.split())
    data = [item, job.specialty, job.focus.strip(), question, sorted(job.tools), sorted(grants)]
    return sha256(json.dumps(data).encode()).hexdigest()


class Assignments:
    def __init__(self, budget: Budget, actor: str, item: str) -> None:
        self.budget, self.actor, self.item = budget, actor, item

    def read(self) -> list[Data]:
        with self.budget.store.transaction(self.budget.scope) as tx:
            held(tx, self.actor, self.item)
            return tx.rows("investigations", item=self.item)

    def grants(self, origin: str) -> set[str]:
        return CUSTOM_TOOLS.intersection(self.budget.policy.allowlists[origin])

    def select(self, origin: str, job: Investigation) -> set[str]:
        defaults = READ_TOOLS[job.specialty]
        granted = self.grants(origin)
        permitted = granted if job.specialty == "custom" else granted & defaults
        if set(job.tools) - permitted:
            raise ResearchError("Choose only permitted read tools")
        selected = set(job.tools) or (defaults & granted)
        if not selected:
            raise ResearchError("No permitted evidence tools for this job")
        return selected

    def schedule(
        self, jobs: list[Investigation], origin: str, parent: str | None, depth: int
    ) -> list[Data]:
        if depth > self.budget.policy.max_depth:
            raise ResearchError("Delegation depth exhausted")
        for job in jobs:
            self.select(origin, job)
        batch = {identity(self.item, job, self.grants(origin)): job for job in jobs}
        with self.budget.store.transaction(self.budget.scope) as tx:
            held(tx, self.actor, self.item)
            existing = tx.rows("investigations", item=self.item)
            # Waiting is only allowed down the tree. A duplicate ancestor or sibling
            # request can otherwise create a cycle between two live checkpoint threads.
            if any(
                row["investigation_id"] in batch
                and row["depth"] < depth
                and row["status"] != "complete"
                for row in existing
            ):
                raise ResearchError("An earlier level is already working on this question")
            keys = {row["investigation_id"] for row in existing}
            if len(keys | batch.keys()) > self.budget.policy.max_investigators:
                raise ResearchError("Investigation limit reached. Reuse earlier results.")
            for key, job in batch.items():
                if key not in keys:
                    tx.write(
                        "schedule_investigation",
                        id=key,
                        item=self.item,
                        origin=origin,
                        parent=parent,
                        depth=depth,
                        assignment=job.model_dump_json(),
                    )
            return [
                r
                for r in tx.rows("investigations", item=self.item)
                if not batch or r["investigation_id"] in batch
            ]

    def update(
        self, key: str, state: str, report: Report | None = None, conversation: str | None = None
    ) -> None:
        with self.budget.store.transaction(self.budget.scope) as tx:
            held(tx, self.actor, self.item)
            if report:
                supporting = set(report.supporting_claim_ids)
                opposing = set(report.contradicting_claim_ids)
                messages = set(report.evidence_msg_ids)
                if supporting & opposing:
                    raise ResearchError("A claim cannot be on both sides")
                rows = tx.rows(
                    "sources", claims=sorted(supporting | opposing), messages=sorted(messages)
                )
                if conversation is not None and any(
                    r["conversation_id"] != conversation for r in rows
                ):
                    raise ResearchError("Summary references a different conversation")
                if (supporting | opposing) - {r["claim_id"] for r in rows} or messages - {
                    r["msg_id"] for r in rows if r["claim_id"] is None
                }:
                    raise ResearchError("Report references unknown evidence")
                if not (supporting or opposing or messages) and report.confidence != "low":
                    raise ResearchError("Uncited reports must have low confidence")
            tx.write(
                "investigation_status",
                item=self.item,
                id=key,
                state=state,
                report=report.model_dump_json() if report else None,
            )
