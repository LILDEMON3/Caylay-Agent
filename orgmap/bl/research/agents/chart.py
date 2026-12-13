"""Tier: BL · Finish research with the orchestrator's explicit, checkpointed reporting graph."""

import asyncio
import json
from hashlib import sha256
from itertools import batched

from langchain.agents import create_agent
from langchain_core.runnables import RunnableConfig
from pydantic import ValidationError

from orgmap.bl.assembly.service import CHART_BATCH, ChartEvidence, InvalidChart, canonicalize
from orgmap.dal.interfaces.results import ResearchReader
from orgmap.shared.agent_config.prompts.research import CHART_RETRY
from orgmap.shared.agent_config.roles import ORCHESTRATOR
from orgmap.shared.agent_config.tools.permissions import CHART_READS
from orgmap.shared.models.results import ChartBatch, ChartPlan, Placement

from .middleware.guard import Guard
from .team import Team


async def finalize(team: Team, reader: ResearchReader, seeds: list[str]) -> None:
    scope = team.budget.scope
    inputs = await asyncio.to_thread(reader.read, scope)
    inputs.seed_rounds.update(dict.fromkeys(seeds, 0))
    canonicalize(inputs)
    evidence = ChartEvidence(scope, inputs)
    placements: list[Placement] = []
    parents: dict[str, str | None] = {}
    for people in batched(evidence.people, CHART_BATCH):
        async with asyncio.timeout(team.config.policy.agent_seconds):
            choices = await review_batch(team, evidence, list(people), parents)
        placements.extend(choices)
        parents.update((row.person_id, row.manager_id) for row in choices)
    chart = ChartPlan(
        evidence_hash=evidence.digest, placements=placements, labels=team.config.labels
    )
    await asyncio.to_thread(reader.save_chart, scope, chart)


async def review_batch(
    team: Team, evidence: ChartEvidence, people: list[str], parents: dict[str, str | None]
) -> list[Placement]:
    # Include previous choices in the checkpoint identity so a changed decision invalidates later work.
    relevant = {m for p in people for m, _ in evidence.options[p].values()}
    chains: dict[str, str | None] = {}
    for manager in sorted(relevant):
        while manager in parents and manager not in chains:
            chains[manager] = parents[manager]
            ancestor = parents[manager]
            if ancestor is None:
                break
            manager = ancestor
    content = json.dumps(
        dict(requested=[evidence.describe(p) for p in people], prior=chains), ensure_ascii=False
    )
    digest = sha256((team.config.digest + evidence.digest + content).encode()).hexdigest()
    thread = f"{team.budget.scope.run_id}/chart/{digest}"
    item = dict(person_id=people[0], question="chart", round=3)
    allowed = CHART_READS.intersection(team.config.policy.allowlists[ORCHESTRATOR])
    tools = [team.wrapper(name, thread, item) for name in sorted(allowed)]
    guard = Guard(ORCHESTRATOR, thread, item, allowed, team.budget, team.service.tracer)
    agent = create_agent(
        team.model,
        tools=tools,
        middleware=[guard],
        checkpointer=team.saver,
        system_prompt=team.config.prompts["chart"]
        + "\n"
        + json.dumps(ChartBatch.model_json_schema()),
        name=ORCHESTRATOR,
    )
    config: RunnableConfig = {
        "configurable": {"thread_id": thread},
        "recursion_limit": team.config.policy.recursion_limit,
    }
    state = await agent.aget_state(config)
    feedback = content
    for attempt in range(team.config.policy.max_attempts):
        if not attempt and state.next:
            output = await agent.ainvoke(None, config)
        elif not attempt and state.values:
            output = state.values
        else:
            output = await agent.ainvoke(
                {"messages": [{"role": "user", "content": feedback}]}, config
            )
        try:
            rows = ChartBatch.model_validate_json(output["messages"][-1].text).placements
            evidence.validate(people, rows, chains)
            return rows
        except ValidationError:
            feedback = CHART_RETRY
        except InvalidChart as exc:
            feedback = str(exc)
    raise InvalidChart("Orchestrator did not return a valid chart within the attempt limit")
