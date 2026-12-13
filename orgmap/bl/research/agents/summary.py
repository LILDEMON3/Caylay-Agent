"""Tier: BL · Carry just one page and a running evidence summary across checkpoints."""

import asyncio
import json
from hashlib import sha256
from time import monotonic

from langchain_core.messages import HumanMessage, RemoveMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph.message import REMOVE_ALL_MESSAGES
from langgraph.graph.state import CompiledStateGraph

from orgmap.shared.inference_constants import SUMMARY_CHARS, SUMMARY_ROWS
from orgmap.shared.models.research import Data, Report

from ..evidence import ResearchError, held
from .assignments import Assignments


def page(assignments: Assignments, actor: str, conversation: str, cursor: list[int]) -> Data:
    segment, skip = cursor
    budget = assignments.budget
    params = dict(
        segment=segment,
        skip=skip,
        conversation=conversation,
        chars=SUMMARY_CHARS,
        rows=SUMMARY_ROWS + 1,
    )
    start = monotonic()
    with budget.store.transaction(budget.scope) as tx:
        held(tx, assignments.actor, assignments.item)
        rows = tx.rows("summary_page", **params)
    budget.store.audit(
        budget.scope,
        actor=actor,
        tool="summary_page",
        digest=sha256(json.dumps(params).encode()).hexdigest(),
        duration=(monotonic() - start) * 1000,
        outcome="success",
        trace=None,
    )
    if not rows:
        raise ResearchError("No eligible conversation text")
    turns: list[Data] = []
    remaining = SUMMARY_CHARS
    next_cursor = None
    for row in rows:
        index = row["segment_index"]
        if not remaining or len(turns) == SUMMARY_ROWS:
            next_cursor = [index, 0]
            break
        fragment = row["fragment"][:remaining]
        turns.append(dict(msg_id=row["msg_id"], speaker=row["speaker_account"], text=fragment))
        remaining -= len(fragment)
        consumed = len(fragment) + (skip if index == segment else 0)
        if consumed < row["total"]:
            next_cursor = [index, consumed]
            break
    return dict(turns=turns, next_cursor=next_cursor)


async def summarize(
    agent: CompiledStateGraph,
    config: RunnableConfig,
    task: Data,
    assignments: Assignments,
    actor: str,
    slots: asyncio.Semaphore,
    retry: bool,
) -> Report:
    state = await agent.aget_state(config)
    output = await agent.ainvoke(None, config) if state.next else state.values
    cursor = [0, 0]
    previous = None
    if output and output.get("messages"):
        # The cursor comes from the worker-authored input, never from generated JSON.
        saved = json.loads(output["messages"][0].text)
        if retry:
            cursor, previous = saved["cursor"], saved["previous"]
        else:
            previous = Report.model_validate_json(output["messages"][-1].text)
            if saved["page"]["next_cursor"] is None:
                return previous
            cursor = saved["page"]["next_cursor"]
            previous = previous.model_dump()
    while True:
        async with slots:
            assignments.budget.charge(actor, calls=1)
            current = await asyncio.to_thread(
                page, assignments, actor, task["job"]["focus"], cursor
            )
        payload = dict(**task, cursor=cursor, previous=previous, page=current)
        output = await agent.ainvoke(
            {
                "messages": [
                    RemoveMessage(id=REMOVE_ALL_MESSAGES),
                    HumanMessage(content=json.dumps(payload, ensure_ascii=False)),
                ]
            },
            config,
        )
        report = Report.model_validate_json(output["messages"][-1].text)
        if current["next_cursor"] is None:
            return report
        cursor, previous = current["next_cursor"], report.model_dump()
