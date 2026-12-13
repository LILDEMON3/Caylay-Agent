"""Tier: BL · Commit assignments before model work and publish only under a live parent lease."""

import json
from hashlib import sha256

from orgmap.shared.models.research import Data, Investigation, Report

from ..evidence import ResearchError, held
from .constants import INVESTIGATORS
from .middleware.guard import Budget


def identity(item: str, job: Investigation) -> str:
    question = " ".join(job.question.split())
    data = [item, job.specialty, job.focus.strip(), question]
    return sha256(json.dumps(data).encode()).hexdigest()


class Assignments:
    def __init__(self, budget: Budget, actor: str, item: str, role: str) -> None:
        self.budget, self.actor, self.item, self.role = budget, actor, item, role

    def schedule(self, jobs: list[Investigation]) -> list[Data]:
        if any(job.specialty not in INVESTIGATORS[self.role] for job in jobs):
            raise ResearchError("Specialty unavailable to the assigned researcher")
        batch = {identity(self.item, job): job for job in jobs}
        with self.budget.store.transaction(self.budget.scope) as tx:
            held(tx, self.actor, self.item)
            existing = tx.rows("investigations", item=self.item)
            keys = {row["investigation_id"] for row in existing}
            if len(keys | batch.keys()) > self.budget.policy.max_investigators:
                raise ResearchError("Investigation limit reached. Reuse earlier results.")
            for key, job in batch.items():
                if key not in keys:
                    tx.write(
                        "schedule_investigation",
                        id=key,
                        item=self.item,
                        assignment=job.model_dump_json(),
                    )
            return [
                r
                for r in tx.rows("investigations", item=self.item)
                if not batch or r["investigation_id"] in batch
            ]

    def update(self, key: str, state: str, report: Report | None = None) -> None:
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
