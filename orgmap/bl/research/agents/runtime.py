"""Tier: BL · Stage 7 reconstructs all capabilities for each authorized run invocation."""

import asyncio
from collections.abc import Callable

from orgmap.dal.interfaces.agents import AgentGateway, Threads
from orgmap.dal.interfaces.results import ResearchReader
from orgmap.shared.models.research import Data
from orgmap.shared.models.scope import RunScope

from ..service import ResearchService
from .chart import finalize
from .configuration import configure
from .expansion import Expansion
from .middleware.guard import Budget
from .middleware.usage import ModelAccounting
from .scheduler import Scheduler
from .team import Team


class Runtime:
    def __init__(
        self,
        service: ResearchService,
        gateway: AgentGateway,
        threads: Threads,
        reader: ResearchReader,
        expand: Callable[[RunScope, Data], None] | None,
    ) -> None:
        self.reader = reader
        self.service, self.gateway, self.threads, self.expand = service, gateway, threads, expand

    def run(self, scope: RunScope, payload: Data) -> None:
        asyncio.run(self.research(scope, payload))

    async def research(self, scope: RunScope, payload: Data) -> None:
        self.service.initialize(scope)
        chat = self.gateway.chat()
        extras = await self.gateway.tools(scope)
        config = configure(
            scope,
            self.service.review.versions,
            getattr(chat, "model_name", type(chat).__name__),
            [tool.name for tool in extras],
            self.gateway.context_policy(),
        )
        accounting = ModelAccounting(scope, self.service.store, config.digest, self.gateway.rates())
        budget = Budget(scope, self.service.store, config.policy, accounting)
        async with self.threads.open(scope, config.digest) as (saver, store):
            team = Team(self.service, self.gateway, config, chat, budget, extras, saver, store)
            scheduler = Scheduler(team, payload)
            async with asyncio.timeout(config.policy.run_seconds):
                await Expansion(scheduler, self.expand).run()
                with self.service.tracer.span("research.orchestrator.chart"):
                    await finalize(team, self.reader, payload.get("seeds", []))
