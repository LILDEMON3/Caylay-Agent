"""Tier: BL · Stage 7 assembles the public Deep Agents API for a single leased question."""

import asyncio
import json

from deepagents import create_deep_agent  # type: ignore[import-untyped]
from deepagents.middleware.subagents import SubAgent  # type: ignore[import-untyped]
from langchain.agents.middleware import InterruptOnConfig
from langchain_core.language_models import BaseChatModel
from langchain_core.tools import BaseTool, StructuredTool
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph.state import CompiledStateGraph
from langgraph.store.base import BaseStore
from pydantic import ValidationError

from orgmap.dal.interfaces.agents import AgentGateway
from orgmap.shared.agent_config.prompts.research import SPECS
from orgmap.shared.agent_config.roles import ORCHESTRATOR
from orgmap.shared.agent_config.tools.helpers import INVESTIGATE
from orgmap.shared.models.research import Data

from ..service import ResearchError, ResearchService
from .configuration import Configuration
from .investigators import Investigators
from .middleware.guard import Budget, Guard


class Team:
    def __init__(
        self,
        service: ResearchService,
        gateway: AgentGateway,
        config: Configuration,
        model: BaseChatModel,
        budget: Budget,
        extras: list[BaseTool],
        saver: BaseCheckpointSaver,
        store: BaseStore,
    ) -> None:
        self.service, self.gateway, self.config = service, gateway, config
        self.model, self.budget, self.extras = model, budget, extras
        self.saver, self.store = saver, store

    def wrapper(self, name: str, thread: str, item: Data) -> BaseTool:
        tool = self.service.tools[name]

        async def run(**kwargs: object) -> str:
            try:
                # claim_items on the orchestrator can only inspect its current lease.
                if name == "claim_items":
                    with self.service.store.transaction(self.budget.scope) as tx:
                        if not tx.rows("assigned", actor=thread):
                            raise ResearchError("This lease has ended")
                result = await asyncio.to_thread(
                    self.service.call,
                    self.budget.scope,
                    thread,
                    name,
                    kwargs,
                    max_round=item["round"],
                    policy=self.config.policy,
                )
                return result.model_dump_json()
            except ResearchError as exc:
                return json.dumps({"rejected": str(exc)})
            except ValidationError as exc:
                return json.dumps(
                    {
                        "rejected": exc.errors(
                            include_input=False, include_context=False, include_url=False
                        )
                    }
                )

        return StructuredTool.from_function(
            name=name,
            description=tool.description,
            coroutine=run,
            args_schema=tool.schema,
            handle_validation_error=True,
        )

    def role(
        self, name: str, thread: str, item: Data, investigators: Investigators | None = None
    ) -> tuple[list[BaseTool], Guard]:
        tools = [
            self.wrapper(tool, thread, item)
            for tool in self.config.policy.allowlists[name]
            if tool != INVESTIGATE
        ]
        if investigators and INVESTIGATE in self.config.policy.allowlists[name]:
            tools.extend(investigators.tools(name))
        tools.extend(self.extras)
        guard = Guard(name, thread, item, {t.name for t in tools}, self.budget, self.service.tracer)
        return tools, guard

    def investigators(self, thread: str, item: Data) -> Investigators | None:
        if not self.config.policy.max_depth or not any(
            INVESTIGATE in names for names in self.config.policy.allowlists.values()
        ):
            return None
        return Investigators(
            thread,
            item,
            self.budget,
            self.config,
            self.gateway,
            self.model,
            self.saver,
            self.service.tracer,
            self.wrapper,
        )

    def build(
        self, thread: str, item: Data, investigators: Investigators | None = None
    ) -> CompiledStateGraph:
        agents: list[SubAgent] = []
        for name, desc in SPECS.items():
            tools, guard = self.role(name, thread, item, investigators)
            agents.append(
                SubAgent(
                    name=name,
                    description=desc,
                    model=self.model,
                    tools=tools,
                    middleware=[guard],
                    system_prompt=self.config.prompts[name],
                )
            )
        tools, guard = self.role(ORCHESTRATOR, thread, item, investigators)
        interrupts: dict[str, bool | InterruptOnConfig] = {}
        if self.config.policy.approval:
            interrupts["propose_expansion"] = {"allowed_decisions": ["approve", "reject"]}
        if self.config.policy.approve_merges:
            interrupts["merge_persons"] = {"allowed_decisions": ["approve", "reject"]}
        return create_deep_agent(
            self.model,
            tools,
            subagents=list(agents),
            system_prompt=self.config.prompts[ORCHESTRATOR],
            backend=self.gateway.backend(self.config.skills),
            skills=["/skills/"],
            middleware=[guard],
            checkpointer=self.saver,
            store=self.store,
            interrupt_on=interrupts or None,
            name=ORCHESTRATOR,
        )
