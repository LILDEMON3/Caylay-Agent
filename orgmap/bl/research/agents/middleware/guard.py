"""Tier: BL · Enforce agent capabilities at dispatch, including Deep Agents built-in tools."""

import asyncio
import json
from collections.abc import Awaitable, Callable
from contextlib import nullcontext
from hashlib import sha256
from time import monotonic

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse
from langchain_core.messages import ToolMessage
from langgraph.prebuilt.tool_node import ToolCallRequest
from langgraph.types import Command

from orgmap.dal.interfaces.research import ResearchStore
from orgmap.shared.agent_config.roles import ORCHESTRATOR, ROLES
from orgmap.shared.agent_config.tools.helpers import INVESTIGATE, SUMMARIZE
from orgmap.shared.agent_config.tools.permissions import BUILTINS
from orgmap.shared.logging import log_context
from orgmap.shared.models.research import Data
from orgmap.shared.models.scope import RunScope
from orgmap.shared.research_config import AgentPolicy
from orgmap.shared.tracing import Tracer

from .usage import ModelAccounting


class BudgetExceeded(RuntimeError):
    """The queue retains ownership until the scheduler can report the interruption."""


class Budget:
    def __init__(
        self,
        scope: RunScope,
        store: ResearchStore,
        policy: AgentPolicy,
        accounting: ModelAccounting,
    ) -> None:
        self.accounting = accounting
        self.scope, self.store, self.policy = scope, store, policy
        self.deadline = monotonic() + policy.run_seconds

    def charge(self, actor: str, calls: int = 0, tokens: int = 0) -> None:
        if monotonic() > self.deadline:
            raise BudgetExceeded("Research deadline exceeded")
        with self.store.transaction(self.scope) as tx:
            for key, call_cap, token_cap in (
                ("run", self.policy.run_calls, self.policy.run_tokens),
                (actor, self.policy.agent_calls, self.policy.agent_tokens),
            ):
                rows = tx.rows("counts", name=key)
                usage = json.loads(rows[0]["content"]) if rows else {"calls": 0, "tokens": 0}
                if usage["calls"] >= call_cap or usage["tokens"] >= token_cap:
                    raise BudgetExceeded("Agent or run budget exhausted")
                usage["calls"] += calls
                usage["tokens"] += tokens
                tx.write("set_state", name=key, content=json.dumps(usage))


class Guard(AgentMiddleware):
    def __init__(
        self,
        role: str,
        thread: str,
        item: Data,
        allowed: set[str],
        budget: Budget,
        tracer: Tracer,
        slots: asyncio.Semaphore | None = None,
        output: int | None = None,
    ) -> None:
        self.actor = f"{thread}/{role}"
        self.item = item
        self.role = role
        self.budget = budget
        self.slots, self.output = slots, output
        self.allowed = (
            allowed
            if slots is not None
            else allowed | BUILTINS | ({"task"} if role == ORCHESTRATOR else set())
        )
        self.tracer = tracer
        self.task_lock = asyncio.Lock()

    async def awrap_model_call(
        self, request: ModelRequest, handler: Callable[[ModelRequest], Awaitable[ModelResponse]]
    ) -> ModelResponse:
        async with self.slots or nullcontext():
            return await self.model_step(request, handler)

    async def model_step(
        self, request: ModelRequest, handler: Callable[[ModelRequest], Awaitable[ModelResponse]]
    ) -> ModelResponse:
        self.budget.charge(self.actor)
        if self.output:
            request = request.override(
                model_settings={**request.model_settings, "max_tokens": self.output}
            )
        tools = [tool for tool in request.tools if getattr(tool, "name", None) in self.allowed]
        with (
            log_context(
                self.budget.scope,
                stage="research",
                agent_id=self.actor,
                person_id=self.item["person_id"],
            ),
            self.tracer.span(f"research.{self.role}.{self.item['question']}.model") as trace,
        ):
            result, tokens = await self.budget.accounting.run(
                request.override(tools=tools), handler, self.role, trace, self.tracer
            )
        if not tokens:
            raise BudgetExceeded("Model returned no token accounting")
        self.budget.charge(self.actor, tokens=tokens)
        return result

    async def awrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], Awaitable[ToolMessage | Command]],
    ) -> ToolMessage | Command:
        call = request.tool_call
        name, args = call["name"], call["args"]
        start = monotonic()
        outcome = "denied"
        trace = None
        try:
            self.budget.charge(self.actor, calls=1)
            if name not in self.allowed or (
                name == "task" and args.get("subagent_type") != ROLES.get(self.item["question"])
            ):
                return ToolMessage(content="Denied by research role", tool_call_id=call["id"] or "")
            with (
                log_context(
                    self.budget.scope,
                    stage="research",
                    agent_id=self.actor,
                    person_id=self.item["person_id"],
                ),
                self.tracer.span(f"research.{self.role}.{self.item['question']}.{name}") as trace,
            ):
                outcome = "error"
                if name == "task":
                    async with self.task_lock:
                        result = await handler(request)
                elif self.slots is not None and name not in {INVESTIGATE, SUMMARIZE}:
                    async with self.slots:
                        result = await handler(request)
                else:
                    result = await handler(request)
                outcome = "success"
                return result
        finally:
            if outcome == "denied" or name in BUILTINS | {
                "task",
                "read_run_summary",
                INVESTIGATE,
                SUMMARIZE,
            }:
                self.budget.store.audit(
                    self.budget.scope,
                    actor=self.actor,
                    tool=name,
                    digest=sha256(
                        json.dumps(args, sort_keys=True, default=str).encode()
                    ).hexdigest(),
                    duration=(monotonic() - start) * 1000,
                    outcome=outcome,
                    trace=trace,
                )
