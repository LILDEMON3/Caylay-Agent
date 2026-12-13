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
from orgmap.shared.inference_constants import INVESTIGATE
from orgmap.shared.models.research import Data, Investigation, Investigations, Report
from orgmap.shared.tracing import Tracer

from ..evidence import ResearchError
from .assignments import Assignments
from .configuration import Configuration
from .constants import READ_TOOLS, ROLES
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
        self.role = ROLES[item["question"]]
        self.assignments = Assignments(budget, thread, item["item_id"], self.role)
        self.slots = asyncio.Semaphore(config.policy.parallel_investigators)
        self.locks: dict[str, asyncio.Lock] = {}

    def tool(self) -> BaseTool:
        return StructuredTool.from_function(
            name=INVESTIGATE,
            args_schema=Investigations,
            coroutine=self.investigate,
            description="Run independent read-only jobs in parallel. Use identical jobs to reuse saved reports. Each report is a lead, never a verdict.",
            handle_validation_error=True,
        )

    async def investigate(self, jobs: list[Investigation]) -> str:
        try:
            rows = self.assignments.schedule(jobs)
            results = await self.batch(rows)
            return json.dumps(results, ensure_ascii=False)
        except ResearchError as exc:
            return json.dumps({"rejected": str(exc)})

    async def resume(self) -> None:
        pending = [
            r for r in self.assignments.schedule([]) if r["status"] in ("pending", "running")
        ]
        if pending:
            await self.batch(pending)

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
        async with self.locks.setdefault(key, asyncio.Lock()), self.slots:
            current = self.assignments.schedule([job])[0]
            result = dict(id=key, specialty=job.specialty, focus=job.focus)
            if current["status"] == "complete":
                return {**result, "report": json.loads(current["report"])}
            if current["attempts"] >= self.config.policy.max_attempts:
                self.assignments.update(key, "failed")
                return {**result, "error": "Investigation exhausted. Check sources directly."}
            self.assignments.update(key, "running")
            try:
                report = await self.run(key, job, current["status"] == "failed")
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

    async def run(self, key: str, job: Investigation, retry: bool) -> Report:
        thread = f"{self.budget.scope.run_id}/investigation/{key}"
        allowed = READ_TOOLS[job.specialty].intersection(self.config.policy.allowlists[self.role])
        tools = [self.wrap(name, thread, self.item) for name in sorted(allowed)]
        guard = Guard(job.specialty, thread, self.item, allowed, self.budget, self.tracer)
        prompt = self.config.prompts["investigator"] + "\n" + json.dumps(Report.model_json_schema())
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
        elif state.values and not retry:
            output = state.values
        else:
            task = dict(
                person_id=self.item["person_id"],
                question=self.item["question"],
                job=job.model_dump(),
            )
            if retry:
                task["revision"] = "Correct the prior report. Use compact JSON and only real IDs."
            output = await agent.ainvoke(
                {"messages": [{"role": "user", "content": json.dumps(task)}]}, config
            )
        return Report.model_validate_json(output["messages"][-1].text)
