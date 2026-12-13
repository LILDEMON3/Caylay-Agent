"""Tier: BL · Expansion can only follow evidence-backed members, with the original anchor."""

import asyncio
import json
from collections import Counter
from collections.abc import Callable

from orgmap.shared.errors import ConfigurationError, PauseRequested
from orgmap.shared.models.graph import GraphQuery
from orgmap.shared.models.research import Data

from .scheduler import Scheduler


class Expansion:
    def __init__(self, scheduler: Scheduler, expand: Callable | None) -> None:
        self.scheduler = scheduler
        self.expand = expand
        self.scope = scheduler.scope
        self.store = scheduler.service.store
        self.policy = scheduler.policy

    async def run(self) -> None:
        while True:
            with self.store.transaction(self.scope) as tx:
                history = tx.rows("previous")
                people = tx.rows("expansion_people")
            last = history[0] if history else {}
            if last.get("stop_reason") in ("fetching", "approval"):
                await self.apply(last, people)
                continue
            await self.scheduler.drain(2)
            if last.get("stop_reason"):
                break
            with self.store.transaction(self.scope) as tx:
                people = tx.rows("expansion_people")
            if not self.plan(people, last):
                break
        await self.scheduler.drain(3)

    def plan(self, people: list[Data], last: Data) -> bool:
        original = [p["account_id"] for p in people if p["origin"] == "input"]
        if not original:
            raise ConfigurationError("Research requires the original prepared seeds")
        number = last.get("round", 0) + 1
        accepted = [p["account_id"] for p in people if p["origin"] and p["origin"] != "input"]
        targets = [p for p in people if not p["origin"] and p["observation"] == "partial"]
        eligible = [
            p
            for p in targets
            if p["value"] in ("core_member", "member") and p["confidence"] in ("medium", "high")
        ]
        capacity = max(0, self.policy.max_total_accounts - len(original) - len(accepted))
        proposed = eligible[: min(capacity, self.policy.max_new_per_round)]
        graph = self.scheduler.service.inspection.graph
        sweep = graph.query(
            self.scope, GraphQuery(tool="seed_expansion_sweep", seeds=original, accepted=accepted)
        )
        score = sweep.details["conductance"]
        core = Counter(
            p["community"] for p in people if p["origin"] == "input" and p["community"] is not None
        )
        anchor = core.most_common(1)[0][0] if core else None
        drift = sum(p["community"] != anchor for p in proposed) / len(proposed) if proposed else 0.0
        reason = None
        if number > self.policy.max_rounds or not capacity:
            reason = "cap"
        elif not proposed:
            reason = "no_candidates"
        elif anchor is None or score is None:
            reason = "unmeasurable"
        elif last and drift > last["drift_metric"]:
            reason = "drift"
        elif last and score >= last["boundary_score"]:
            reason = "conductance"
        chosen = [p["account_id"] for p in proposed] if not reason else []
        rejected = {
            p["account_id"]: reason or ("cap" if p in eligible else "relation_or_confidence")
            for p in targets
            if p["account_id"] not in chosen
        }
        self.save(number, targets, chosen, rejected, drift, score, reason)
        return bool(chosen)

    def save(
        self,
        number: int,
        targets: list[Data],
        chosen: list[str],
        rejected: Data,
        drift: float,
        score: float | None,
        reason: str | None,
    ) -> None:
        state = reason or ("approval" if self.policy.approval else "fetching")
        with self.store.transaction(self.scope) as tx:
            tx.write(
                "plan",
                number=number,
                candidates=json.dumps(targets),
                accepted=json.dumps(chosen),
                rejected=json.dumps(rejected),
                drift=drift,
                boundary=score,
                reason=state,
            )
            info = dict(
                research_thread=f"expansion/{number}",
                accounts=chosen,
                reason=state,
                drift=drift,
                conductance=score,
            )
            tx.write(
                "post",
                actor="scheduler",
                person=None,
                kind="approval" if state == "approval" else "expansion_round",
                body=json.dumps(info),
                reply=None,
                verdict=None,
            )

    async def apply(self, last: Data, people: list[Data]) -> None:
        number = last["round"]
        payload = self.scheduler.payload
        if last["stop_reason"] == "approval":
            if payload.get("research_thread") != f"expansion/{number}" or payload.get(
                "research_decision"
            ) not in ("approve", "reject"):
                raise PauseRequested("Expansion requires review of the proposed accounts")
            decision = payload.pop("research_decision")
            with self.store.transaction(self.scope) as tx:
                tx.write(
                    "round_status",
                    number=number,
                    reason="fetching" if decision == "approve" else "declined",
                )
            if decision == "reject":
                return
        if not self.expand:
            raise ConfigurationError("Provide the guarded expansion pipeline")
        seeds = [p["account_id"] for p in people if p["origin"] == "input"]
        batch = {
            **payload,
            "seeds": seeds,
            "round": number,
            "expansion": json.loads(last["accepted"]),
        }
        await asyncio.to_thread(self.expand, self.scope, batch)
        self.scheduler.service.initialize(self.scope)
        with self.store.transaction(self.scope) as tx:
            tx.write("reconsider", number=number)
            tx.write("supersede")
            tx.write("round_status", number=number, reason=None)
