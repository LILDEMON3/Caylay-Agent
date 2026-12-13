"""Tier: BL · Isolated read-only LangGraph threads return compact leads to one specialist."""

import asyncio
import json
from collections.abc import Callable

from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langchain_core.runnables import RunnableConfig
from langchain_core.runnables.config import var_child_runnable_config
from langchain_core.tools import BaseTool, StructuredTool
from langgraph.checkpoint.base import BaseCheckpointSaver
from pydantic import ValidationError

from orgmap.dal.interfaces.agents import AgentGateway
from orgmap.shared.inference_constants import INVESTIGATE, SUMMARIZE
from orgmap.shared.models.research import Data, Investigation, Investigations, Report, Summarize
from orgmap.shared.tracing import Tracer

from ..evidence import ResearchError
from .assignments import Assignments
from .configuration import Configuration
from .constants import INVESTIGATION_INSTRUCTIONS, SUMMARY_PROMPT
from .middleware.guard import Budget, Guard


class Investigators:
    def __init__(
        self,
        thread: str,
        item: Data,
        budget: Budget,
        config: Configuration,
        gateway: AgentGateway,
        model: BaseChatModel,
        saver: BaseCheckpointSaver,
        tracer: Tracer,
        wrap: Callable[[str, str, Data], BaseTool],
    ) -> None:
        self.item, self.budget, self.config = item, budget, config
        self.gateway, self.model, self.saver = gateway, model, saver
        self.tracer, self.wrap = tracer, wrap
        self.assignments = Assignments(budget, thread, item["item_id"])
        self.slots = asyncio.Semaphore(config.policy.parallel_investigators)
        self.locks: dict[str, asyncio.Lock] = {}

    def tools(self, origin: str, parent: str | None = None, depth: int = 1) -> list[BaseTool]:
        if depth > self.config.policy.max_depth:
            return []

        async def investigate(jobs: list[Investigation]) -> str:
            try:
                if not jobs:
                    return self.saved(origin)
                rows = self.assignments.schedule(jobs, origin, parent, depth)
                results = await self.batch(rows)
                return json.dumps(results, ensure_ascii=False)
            except ResearchError as exc:
                return json.dumps({"rejected": str(exc)})

        async def summarize(conversation_id: str, question: str) -> str:
            return await investigate(
                [Investigation(specialty="summary", focus=conversation_id, question=question)]
            )

        tools: list[BaseTool] = [
            StructuredTool.from_function(
                name=INVESTIGATE,
                args_schema=Investigations,
                coroutine=investigate,
                description="Delegate your own read-only tasks in parallel. Empty jobs lists existing leads. Identical jobs reuse saved reports.",
                handle_validation_error=True,
            )
        ]
        if "get_transcript" in self.assignments.grants(origin):
            tools.append(
                StructuredTool.from_function(
                    name=SUMMARIZE,
                    args_schema=Summarize,
                    coroutine=summarize,
                    description="Ask a fresh agent to read a conversation by ID and return a focused summary with message IDs.",
                    handle_validation_error=True,
                )
            )
        return tools

    def saved(self, origin: str) -> str:
        return json.dumps(
            [
                dict(
                    id=row["investigation_id"],
                    assignment=json.loads(row["assignment"]),
                    status=row["status"],
                    summary=json.loads(row["report"])["summary"] if row["report"] else None,
                )
                for row in self.assignments.read()
                if self.assignments.grants(row["origin"]) == self.assignments.grants(origin)
            ],
            ensure_ascii=False,
        )

    async def resume(self) -> None:
        pending = [
            row for row in self.assignments.read() if row["status"] in ("pending", "running")
        ]
        # Restore descendants first so parent replay can immediately reuse their reports.
        for depth in sorted({row["depth"] for row in pending}, reverse=True):
            await self.batch([row for row in pending if row["depth"] == depth])

    async def batch(self, rows: list[Data]) -> list[Data]:
        # Do not inherit the caller graph's checkpoint namespace or conversation state.
        async with asyncio.TaskGroup() as group:
            tasks = [group.create_task(self.one(row)) for row in rows]
        return [task.result() for task in tasks]

    async def one(self, row: Data) -> Data:
        # Preserve the worker lease and trace while isolating LangGraph state.
        var_child_runnable_config.set(None)
        key = row["investigation_id"]
        job = Investigation.model_validate_json(row["assignment"])
        async with self.locks.setdefault(key, asyncio.Lock()):
            current = next(r for r in self.assignments.read() if r["investigation_id"] == key)
            result = dict(id=key, specialty=job.specialty, focus=job.focus)
            if current["status"] == "complete":
                return {**result, "report": json.loads(current["report"])}
            if current["attempts"] >= self.config.policy.max_attempts:
                self.assignments.update(key, "failed")
                return {**result, "error": "Investigation exhausted. Check sources directly."}
            self.assignments.update(key, "running")
            try:
                report = await self.run(current, job)
                if not await self.gateway.report_fits(report.model_dump_json()):
                    raise ResearchError("Report too long")
                self.assignments.update(key, "complete", report)
                return {**result, "report": report.model_dump()}
            except (ResearchError, ValidationError):
                self.assignments.update(key, "failed")
                return {
                    **result,
                    "error": "Invalid report. Retry compactly or inspect sources directly.",
                }

    async def run(self, row: Data, job: Investigation) -> Report:
        key, origin = row["investigation_id"], row["origin"]
        thread = f"{self.budget.scope.run_id}/investigation/{key}"
        allowed = self.assignments.select(origin, job)
        reads = {name: self.wrap(name, thread, self.item) for name in sorted(allowed)}
        helpers = self.tools(origin, key, row["depth"] + 1)
        tools = [*reads.values(), *helpers]
        guard = Guard(
            job.specialty,
            thread,
            self.item,
            {t.name for t in tools},
            self.budget,
            self.tracer,
            self.slots,
            self.gateway.context_policy()["report"],
        )
        prompt = self.config.prompts["investigator"] + "\n" + json.dumps(Report.model_json_schema())
        if helpers:
            prompt += "\n" + INVESTIGATION_INSTRUCTIONS
        if job.specialty == "summary":
            prompt += "\n" + SUMMARY_PROMPT
        agent = create_agent(
            self.model,
            tools=tools,
            system_prompt=prompt,
            middleware=[guard],
            checkpointer=self.saver,
        )
        config: RunnableConfig = {
            "configurable": {"thread_id": thread},
            "recursion_limit": self.config.policy.recursion_limit,
        }
        state = await agent.aget_state(config)
        if state.next:
            output = await agent.ainvoke(None, config)
        elif state.values and row["status"] != "failed":
            output = state.values
        else:
            task = dict(
                person_id=self.item["person_id"],
                question=self.item["question"],
                job=job.model_dump(),
            )
            if job.specialty == "summary":
                # The requesting model sees the report only. The original page lives in
                # the investigator's private checkpoint and uses the same audited reader.
                async with self.slots:
                    self.budget.charge(guard.actor, calls=1)
                    page = await reads["get_transcript"].ainvoke({"session_ids": [job.focus]})
                details = json.loads(page).get("details", {})
                if not details.get("text"):
                    raise ResearchError("No transcript available for this conversation")
                task["first_page"] = details
            if row["status"] == "failed":
                task["revision"] = "Correct the prior report. Use compact JSON and only real IDs."
            output = await agent.ainvoke(
                {"messages": [{"role": "user", "content": json.dumps(task)}]}, config
            )
        return Report.model_validate_json(output["messages"][-1].text)
