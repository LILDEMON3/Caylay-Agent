"""Tier: BL · Stage 7 routes HTTP and in-process tools through the same evidence and audit gates."""

import json
from collections.abc import Callable
from dataclasses import dataclass
from hashlib import sha256
from time import monotonic

import structlog
from pydantic import BaseModel, create_model

from orgmap.shared.agent_config.tools.graph import GRAPH_TOOLS
from orgmap.shared.agent_config.tools.research import PREVIEW, RESEARCH
from orgmap.shared.agent_config.tools.views import READ_PREFIX, SQL_CAP, VIEWS
from orgmap.shared.constants import EVIDENCE_PAGE_SIZE
from orgmap.shared.logging import log_context
from orgmap.shared.models import research as m
from orgmap.shared.models.graph import GraphQuery
from orgmap.shared.models.scope import RunScope
from orgmap.shared.research_config import ResearchPolicy
from orgmap.shared.tracing import Tracer

from .contest import Review
from .entities import decide
from .evidence import ResearchError, held
from .inspection import Inspection
from .verdicts import submit


@dataclass(frozen=True)
class Invocation:
    scope: RunScope
    actor: str
    trace: str | None
    policy: ResearchPolicy
    max_round: int


@dataclass(frozen=True)
class Tool:
    description: str
    schema: type[BaseModel]
    run: Callable


def graph_tool(inspection: Inspection, name: str, description: str) -> Tool:
    def query(ctx: Invocation, params: GraphQuery) -> m.Result:
        if params.tool != name:
            raise ResearchError("Graph tool name mismatch")
        result = inspection.graph.query(ctx.scope, params)
        return m.Result(rows=result.rows, details=result.model_dump(mode="json", exclude={"rows"}))

    schema = create_model(f"Graph_{name}", __base__=GraphQuery, tool=(str, name))
    return Tool(description, schema, query)


class ResearchService:
    def __init__(
        self, review: Review, inspection: Inspection, tracer: Tracer, policy: ResearchPolicy
    ) -> None:
        self.review = review
        self.store = review.store
        self.inspection = inspection
        self.tracer = tracer
        self.policy = policy
        self.tools = self._catalog()

    def _catalog(self) -> dict[str, Tool]:
        graph = {
            name: graph_tool(self.inspection, name, desc) for name, desc in GRAPH_TOOLS.items()
        }
        handlers: dict[str, Callable] = {
            "get_dossier": lambda c, r: self.inspection.dossier(c.scope, r.person_id),
            "get_sources": self.sources,
            "get_transcript": lambda c, r: self.inspection.transcript(c.scope, r),
            "sql_query": self.sql_read,
            "search_mentions": self.search,
            "get_mentions": self.mentions,
            "mention_candidates": self.candidates,
            "splink_candidates": self.identities,
            "resolve_entity": self.entity,
            "merge_persons": self.entity,
            "split_person": self.entity,
            "claim_items": self.claim,
            "release_item": self.release,
            "submit_verdict": self.verdict,
            "mark_unresolved": self.unresolved,
            "post_finding": self.post,
            "read_findings": self.board,
            "propose_expansion": self.propose,
        }
        return {
            **graph,
            **{name: graph[target] for name, target in PREVIEW.items()},
            **{
                name: Tool(description, schema, handlers[name])
                for name, (description, schema) in RESEARCH.items()
            },
        }

    def initialize(self, scope: RunScope) -> None:
        with self.store.transaction(scope) as tx:
            for operation in ("schema", "views", "queue"):
                tx.write(operation)

    def call(
        self,
        scope: RunScope,
        actor: str,
        name: str,
        data: m.Data,
        *,
        max_round: int = 3,
        policy: ResearchPolicy | None = None,
    ) -> m.Result:
        start = monotonic()
        digest = sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()
        trace = None
        outcome = "rejected"
        person = data.get("person_id")
        with log_context(
            scope,
            stage="research",
            agent_id=actor,
            person_id=person if isinstance(person, str) else None,
        ):
            try:
                if name not in self.tools:
                    raise ResearchError("Unknown research tool")
                with self.tracer.span("research." + name) as trace:
                    tool = self.tools[name]
                    request = tool.schema.model_validate(data)
                    result = tool.run(
                        Invocation(scope, actor, trace, policy or self.policy, max_round), request
                    )
                    outcome = "success"
                    return result
            finally:
                duration = (monotonic() - start) * 1000
                structlog.get_logger().info(
                    "research_tool",
                    reason_code=name if name in self.tools else "unknown",
                    outcome=outcome,
                    duration_ms=duration,
                )
                self.store.audit(
                    scope,
                    actor=actor,
                    tool=name,
                    digest=digest,
                    duration=duration,
                    outcome=outcome,
                    trace=trace,
                )

    def sources(self, ctx: Invocation, request: m.References) -> m.Result:
        with self.store.transaction(ctx.scope) as tx:
            return m.Result(
                rows=tx.rows("sources", claims=request.claim_ids, messages=request.msg_ids)
            )

    def sql_read(self, ctx: Invocation, request: m.SQL) -> m.Result:
        tokens = request.sql.strip().removesuffix(";").casefold().split()
        if tokens[:-1] != READ_PREFIX or tokens[-1] not in VIEWS:
            raise ResearchError("Only SELECT * FROM one documented run view is allowed")
        rows = self.store.view(ctx.scope, tokens[-1], ctx.policy.sql_timeout)
        return m.Result(rows=rows[:SQL_CAP], details={"truncated": len(rows) > SQL_CAP})

    def search(self, ctx: Invocation, request: m.Search) -> m.Result:
        with self.store.transaction(ctx.scope) as tx:
            return m.Result(
                rows=tx.rows(
                    "search",
                    query=request.text,
                    offset=request.offset,
                    threshold=ctx.policy.trigram,
                )
            )

    def mentions(self, ctx: Invocation, request: m.Mentions) -> m.Result:
        with self.store.transaction(ctx.scope) as tx:
            return m.Result(
                rows=tx.rows(
                    "mentions",
                    person=request.person_id,
                    cluster=request.cluster,
                    offset=request.offset,
                    cap=50,
                )
            )

    def candidates(self, ctx: Invocation, request: m.Cluster) -> m.Result:
        with self.store.transaction(ctx.scope) as tx:
            return m.Result(rows=tx.rows("candidates", cluster=request.cluster))

    def identities(self, ctx: Invocation, request: m.Candidate) -> m.Result:
        with self.store.transaction(ctx.scope) as tx:
            return m.Result(rows=tx.rows("identities", person=request.account_or_person))

    def entity(self, ctx: Invocation, request: m.Merge | m.Split | m.Resolution) -> m.Result:
        with self.store.transaction(ctx.scope) as tx:
            return decide(tx, ctx.actor, request, ctx.policy.fuzzy)

    def claim(self, ctx: Invocation, request: m.Batch) -> m.Result:
        with self.store.transaction(ctx.scope) as tx:
            if ctx.actor.startswith(str(ctx.scope.run_id) + "/"):
                assigned = tx.rows("assigned", actor=ctx.actor)
                if assigned:
                    return m.Result(rows=assigned)
            tx.write("queue")
            tx.write("populate", boundary=ctx.policy.boundary, max_round=ctx.max_round)
            rows = tx.rows(
                "claim",
                actor=ctx.actor,
                question=request.question,
                n=request.n,
                lease=ctx.policy.lease_seconds,
                max_round=ctx.max_round,
            )
            return m.Result(rows=rows, details={"remaining": tx.rows("progress")})

    def release(self, ctx: Invocation, request: m.Item) -> m.Result:
        with self.store.transaction(ctx.scope) as tx:
            row = held(tx, ctx.actor, request.item_id)
            tx.write("finish", state="open", item=request.item_id, detail=row["detail"])
            return m.Result(details={"status": "open"})

    def verdict(self, ctx: Invocation, request: m.Verdict) -> m.Result:
        return submit(self.review, ctx.scope, ctx.actor, request, ctx.trace, ctx.policy)

    def unresolved(self, ctx: Invocation, request: m.Unresolved) -> m.Result:
        with self.store.transaction(ctx.scope) as tx:
            held(tx, ctx.actor, request.item_id)
            tx.write(
                "finish", state="unresolved", item=request.item_id, detail=request.model_dump_json()
            )
            return m.Result(details={"status": "unresolved"})

    def post(self, ctx: Invocation, request: m.Finding) -> m.Result:
        with self.store.transaction(ctx.scope) as tx:
            return m.Result(
                rows=tx.rows(
                    "post",
                    actor=ctx.actor,
                    person=request.person_id,
                    kind=request.kind,
                    body=request.body,
                    verdict=None,
                    reply=request.reply_to,
                )
            )

    def messages(self, scope: RunScope, kind: str | None, offset: int) -> m.Result:
        rows = self.store.view(scope, "v_board", self.policy.sql_timeout, kind=kind, offset=offset)
        return m.Result(rows=rows)

    def evidence(self, scope: RunScope, dataset: m.EvidenceSet, term: str, offset: int) -> m.Result:
        rows = self.store.view(
            scope,
            f"v_review_{dataset}",
            self.policy.sql_timeout,
            term=term.strip(),
            page_offset=offset,
            page_size=EVIDENCE_PAGE_SIZE,
        )
        return m.Result(rows=rows)

    def investigations(self, scope: RunScope, item: str | None, offset: int) -> m.Result:
        rows = self.store.view(
            scope, "v_investigations", self.policy.sql_timeout, item=item, offset=offset
        )
        for row in rows:
            row["assignment"] = json.loads(row["assignment"])
            if row["report"]:
                row["report"] = json.loads(row["report"])
        return m.Result(rows=rows)

    def expansion_rounds(self, scope: RunScope) -> m.Result:
        rows = self.store.view(scope, "v_expansion", self.policy.sql_timeout)
        for row in rows:
            for key in ("candidates", "accepted", "rejected"):
                row[key] = json.loads(row[key])
        return m.Result(rows=rows)

    def board(self, ctx: Invocation, request: m.Filters) -> m.Result:
        with self.store.transaction(ctx.scope) as tx:
            return m.Result(
                rows=tx.rows(
                    "board", person=request.person_id, kind=request.kind, offset=request.offset
                )
            )

    def propose(self, ctx: Invocation, request: m.Proposal) -> m.Result:
        with self.store.transaction(ctx.scope) as tx:
            return m.Result(
                rows=tx.rows(
                    "post",
                    actor=ctx.actor,
                    person=None,
                    kind="expansion",
                    body=request.model_dump_json(),
                    verdict=None,
                    reply=None,
                )
            )


__all__ = ["ResearchError", "ResearchService"]
