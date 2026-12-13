"""Tier: BL · Queue bounded trials in test and leave every production change to review."""

from collections.abc import Callable
from dataclasses import dataclass
from time import monotonic
from typing import Any
from uuid import UUID

import structlog

from orgmap.bl.extraction.service import Predictor
from orgmap.bl.feedback.service import Feedback, ReviewError, VersionService, difference
from orgmap.bl.optimization.dataset import Limits, split
from orgmap.bl.optimization.metric import evaluate, gate
from orgmap.bl.optimization.programs import Program, Verdict, extractor_program, verdict_program
from orgmap.bl.optimization.reflection import Reflect
from orgmap.bl.pipeline.service import PipelineService
from orgmap.dal.interfaces.llm import LLMClient
from orgmap.dal.interfaces.optimization import Examples, OptimizationStore
from orgmap.shared.models.feedback import Version
from orgmap.shared.models.optimization import Example, Optimization, Optimize, Submitted
from orgmap.shared.models.scope import OrganizationScope, RunScope


class BudgetExceeded(Exception):
    """A consumed budget must not be reset by retrying the worker job."""


@dataclass
class Providers:
    extractor: Callable[[Callable[[], None]], Predictor]
    verdict: Callable[[Callable[[], None]], Verdict]
    llm: Callable[[Callable[[], None]], LLMClient]
    model: Callable[[bool], str]


@dataclass
class Trials:
    versions: VersionService
    store: OptimizationStore
    limits: Limits

    def active(self, scope: OrganizationScope, request: Optimize) -> tuple[Version, Version]:
        if scope.env != "test":
            raise ReviewError("Optimization is limited to test")
        prod = OrganizationScope(organization_id=scope.organization_id, env="prod")
        source = self.versions.current(scope, request.kind, request.name)
        baseline = self.versions.current(prod, request.kind, request.name)
        if not source or not baseline:
            raise ReviewError("Select a component active in both test and production")
        return source, baseline

    def submit(
        self, scope: OrganizationScope, request: Optimize, pipeline: PipelineService
    ) -> Submitted:
        if request.max_calls > self.limits.max_calls or request.seconds > self.limits.max_seconds:
            raise ReviewError("Requested budget exceeds deployment limits")
        run = RunScope(**scope.model_dump(), run_id=request.run_id)
        pipeline.require_run(run)
        source, baseline = self.active(scope, request)
        record = Optimization(
            request=request, source_id=source.version_id, baseline_id=baseline.version_id
        )
        self.store.create(run, record)
        try:
            job = pipeline.enqueue(
                run, "optimize", {"opt_id": str(record.opt_id)}, str(record.opt_id)
            )
        except Exception:
            record.decision = "failed"
            record.reason = "enqueue_failed"
            self.store.save(run, record)
            raise
        return Submitted(opt_id=record.opt_id, job_id=job.job_id)

    def get(self, scope: OrganizationScope, opt_id: UUID) -> Optimization:
        record = self.store.get(scope, opt_id)
        if record is None:
            raise ReviewError("Unknown optimization")
        return record


@dataclass
class Optimizer:
    trials: Trials
    feedback: Feedback
    reader: Examples
    providers: Providers

    def run(self, scope: RunScope, payload: dict[str, Any]) -> None:
        record = self.trials.get(scope, UUID(payload["opt_id"]))
        if record.request.run_id != scope.run_id or record.decision != "queued":
            raise ReviewError("No queued optimization for this run")
        started = monotonic()
        record.decision = "running"
        self.trials.store.save(scope, record)
        try:
            self._optimize(scope, record, started)
        except Exception as exc:
            record.decision = "failed"
            record.reason = str(exc) if isinstance(exc, ReviewError) else type(exc).__name__
            raise
        finally:
            record.elapsed_s = monotonic() - started
            self.trials.store.save(scope, record)
            structlog.get_logger().info(
                "optimization.finished",
                outcome=record.decision,
                duration_ms=int(record.elapsed_s * 1000),
            )

    def _optimize(self, scope: RunScope, record: Optimization, started: float) -> None:
        from orgmap.bl.optimization.gepa import ProductionAdapter, evolve

        req = record.request
        source, baseline = self.trials.active(scope, req)
        if (source.version_id, baseline.version_id) != (record.source_id, record.baseline_id):
            raise ReviewError("Version changed before trial")
        limits = self.trials.limits
        train, held = split(scope, req, self.feedback, self.reader, limits)
        record.train = sorted({p for item in train for p in item.people})
        record.held_out = sorted({p for item in held for p in item.people})
        self.trials.store.save(scope, record)

        def charge() -> None:
            if monotonic() - started >= req.seconds or not self.trials.store.reserve(
                scope, record.opt_id
            ):
                raise BudgetExceeded

        extractor = req.kind == "prompt" and req.name == "extractor"
        if extractor:
            program = extractor_program(
                self.providers.extractor(charge), self.reader, self.trials.versions
            )
        else:
            program = verdict_program(self.providers.verdict(charge), req.kind, req.name)
        settings = self.feedback.settings
        adapter = ProductionAdapter(program, train, settings.calibration_target)
        reflect = Reflect(scope, source, self.providers.llm(charge), settings.skill_bytes)
        body = evolve(
            adapter, reflect, self.providers.model(extractor), limits.metric_calls, req.seed
        )
        if not body or body == source.body:
            record.decision = "rejected"
            record.reason = "no_permitted_mutation"
            return
        self._evaluate(program, held, baseline, body, record)
        if monotonic() - started >= req.seconds:
            raise BudgetExceeded
        self._save_candidate(scope, source, body, record)

    def _evaluate(
        self,
        program: Program,
        held: list[Example],
        baseline: Version,
        body: str,
        record: Optimization,
    ) -> None:
        target = self.feedback.settings.calibration_target
        record.scores["prod"] = evaluate(program, baseline.body, held, target)
        record.scores["candidate"] = evaluate(program, body, held, target)
        record.reason = gate(record.scores["prod"], record.scores["candidate"])
        record.decision = "rejected" if record.reason else "eligible"

    def _save_candidate(
        self, scope: RunScope, source: Version, body: str, record: Optimization
    ) -> None:
        candidate = Version(
            kind=source.kind,
            name=source.name,
            purpose=source.purpose,
            parent_id=source.version_id,
            created_by="gepa",
            status="test",
            body=body,
            diff=difference(source.body, body),
            metrics={
                "eligible": record.decision == "eligible",
                "baseline": str(record.baseline_id),
                "opt_id": str(record.opt_id),
                "scores": record.model_dump(mode="json")["scores"],
            },
        )
        self.trials.versions.store.save(scope, candidate)
        record.candidate_id = candidate.version_id
