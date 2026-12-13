"""Tier: BL · Stage 7 leases work before entering the model and verifies closure afterwards."""

import asyncio
import json
from hashlib import sha256
from uuid import uuid4

from langchain_core.runnables import RunnableConfig
from langgraph.types import Command

from orgmap.shared.agent_config.roles import ROLES
from orgmap.shared.errors import PauseRequested
from orgmap.shared.models.research import Data

from ..evidence import ResearchError
from ..verdicts import critique_next
from .team import Team


class Scheduler:
    def __init__(self, team: Team, payload: Data) -> None:
        self.team, self.service = team, team.service
        self.scope = team.budget.scope
        self.policy = team.config.policy
        self.payload = payload

    def batch(self, max_round: int) -> list[Data]:
        with self.service.store.transaction(self.scope) as tx:
            rows = tx.rows(
                "recover",
                lease=self.policy.lease_seconds,
                prefix=f"{self.scope.run_id}/",
                max_round=max_round,
            )
            waiting = tx.rows("waiting", max_round=max_round)
        if waiting:
            return [json.loads(row["item"]) for row in waiting]
        if rows:
            return sorted(rows, key=lambda row: row["claimed_by"])[: self.policy.workers]
        for _ in range(self.policy.workers):
            actor = f"{self.scope.run_id}/{uuid4()}"
            claim = self.service.call(
                self.scope, actor, "claim_items", {}, max_round=max_round, policy=self.policy
            )
            if not claim.rows:
                break
            rows.append({**claim.rows[0], "claimed_by": actor})
        if not rows and any(r["round"] <= max_round for r in claim.details["remaining"]):
            raise ResearchError("Another reviewer holds an active claim")
        return rows

    async def drain(self, max_round: int) -> None:
        while True:
            while await asyncio.to_thread(critique_next, self.service.review, self.scope):
                continue
            rows = self.batch(max_round)
            if not rows:
                return
            outcomes = await asyncio.gather(
                *(self.execute(row) for row in rows), return_exceptions=True
            )
            for result in outcomes:
                if isinstance(result, BaseException):
                    raise result
            if any(outcomes):
                raise PauseRequested("Research approval pending. Inspect findings")

    def approval(self, thread: str, interrupts: tuple) -> Command | None:
        decision = self.payload.get("research_decision")
        if self.payload.get("research_thread") != thread or decision not in ("approve", "reject"):
            return None
        responses = {}
        for interrupt in interrupts:
            count = len(interrupt.value["action_requests"])
            responses[interrupt.id] = {"decisions": [{"type": decision} for _ in range(count)]}
        self.payload.pop("research_decision")
        return Command(resume=responses)

    async def execute(self, item: Data) -> bool:
        actor = item["claimed_by"]
        investigators = self.team.investigators(actor, item)
        graph = self.team.build(actor, item, investigators)
        config: RunnableConfig = {
            "configurable": {"thread_id": actor},
            "recursion_limit": self.policy.recursion_limit,
            "metadata": {
                **self.scope.model_dump(mode="json"),
                "person_id": item["person_id"],
                "question": item["question"],
                "research_hash": self.team.config.digest,
            },
        }
        state = await graph.aget_state(config)
        data: Data | Command | None = None
        if state.interrupts:
            ticket = self.remember(item, state.interrupts)
            data = self.approval(ticket, state.interrupts)
            if data is None:
                return True
        elif not state.next:
            text = json.dumps(dict(item=item, specialist=ROLES[item["question"]]))
            data = {"messages": [{"role": "user", "content": text}]}
        with self.service.tracer.span("research.agent"):
            async with asyncio.timeout(self.policy.agent_seconds):
                if investigators and not state.interrupts:
                    await investigators.resume()
                result = await graph.ainvoke(data, config)
        if interrupted := result.get("__interrupt__"):
            self.remember(item, interrupted)
            return True
        with self.service.store.transaction(self.scope) as tx:
            tx.write("resumed", actor=actor)
        self.check_closed(item)
        return False

    def remember(self, item: Data, interrupts: tuple) -> str:
        actor = item["claimed_by"]
        ids = json.dumps([x.id for x in interrupts])
        ticket = actor + "/" + sha256(ids.encode()).hexdigest()
        body = json.dumps(
            dict(research_thread=ticket, requests=[x.value for x in interrupts]), default=str
        )
        with self.service.store.transaction(self.scope) as tx:
            if not any(row["ticket"] == ticket for row in tx.rows("waiting", max_round=3)):
                tx.write(
                    "interrupt",
                    actor=actor,
                    number=item["round"],
                    item=json.dumps(item),
                    ticket=ticket,
                )
                tx.write(
                    "post",
                    actor="scheduler",
                    person=item["person_id"],
                    kind="approval",
                    body=body,
                    verdict=None,
                    reply=None,
                )
        return ticket

    def check_closed(self, item: Data) -> None:
        actor = item["claimed_by"]
        with self.service.store.transaction(self.scope) as tx:
            assigned = tx.rows("assigned", actor=actor)
        for row in assigned:
            if row["attempts"] >= self.policy.max_attempts:
                raise ResearchError(
                    "Agent returned without closing an item within the attempt limit"
                )
            self.service.call(self.scope, actor, "release_item", {"item_id": row["item_id"]})
