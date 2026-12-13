"""Tier: BL · Schedule one stage or an explicit ordered pipeline snapshot."""

from collections.abc import Callable, Iterable
from typing import Any
from uuid import UUID, uuid4

from orgmap.bl.pipeline.traces import Traces as Traces
from orgmap.bl.pipeline.traces import TraceUnavailable as TraceUnavailable
from orgmap.dal.interfaces.queue import RunStore, WorkerQueue
from orgmap.shared.constants import QueueDefaults as policy
from orgmap.shared.errors import (
    DatabaseRoutingError,
    InvalidSubmission,
    JobConflictError,
    RunNotFoundError,
    UnknownStageError,
)
from orgmap.shared.models.jobs import (
    CreatedRun,
    Enqueued,
    JobRequest,
    JobStatus,
    OrganizationLabel,
    RunPage,
    RunStatus,
    RunSubmission,
)
from orgmap.shared.models.scope import OrganizationScope, RunScope
from orgmap.shared.types import Environment


class PipelineService:
    def __init__(
        self,
        runs: RunStore,
        queue: WorkerQueue,
        stages: Iterable[str],
        max_attempts: int,
        validate_submission: Callable[[RunSubmission], None],
        active_versions: Callable[[OrganizationScope], dict[str, str]],
    ) -> None:
        self._validate_submission = validate_submission
        self._active_versions = active_versions
        self._runs = runs
        self._queue = queue
        self._stages = tuple(stages)
        self._max_attempts = max_attempts

    def require_active(self, scope: OrganizationScope) -> None:
        self._runs.check_route(scope)

    def organizations(self) -> list[OrganizationLabel]:
        return self._runs.organizations(None)

    def resolve_name(self, name: str, env: Environment) -> OrganizationScope:
        """Display names are not unique. Never guess which database should receive a run."""
        matches = self._runs.organizations(name)
        if not matches:
            raise DatabaseRoutingError("Unknown or inactive organization")
        if len(matches) > 1:
            raise JobConflictError(
                "Multiple active organizations share this name. Use the ID route."
            )
        scope = OrganizationScope(organization_id=matches[0].organization_id, env=env)
        self.require_active(scope)
        return scope

    def history(
        self,
        scope: OrganizationScope,
        cursor: UUID | None,
        status: str | None,
        prefix: str,
        limit: int,
    ) -> RunPage:
        rows = self._runs.history(scope, cursor, status, prefix, limit + 1)
        return RunPage(
            items=rows[:limit], next_cursor=rows[limit - 1].run_id if len(rows) > limit else None
        )

    def health(self) -> bool:
        return self._runs.health()

    def create(
        self, scope: OrganizationScope, request: RunSubmission, defer: bool = False
    ) -> CreatedRun:
        """A deferred run reserves its ID for attaching sources before the first job."""
        run = RunScope(**scope.model_dump(), run_id=uuid4())
        _check_payload(request.params)
        if defer and request.sources:
            raise InvalidSubmission("Use immediate submission for inline source bindings")
        if not defer:
            self._validate_submission(request)
        if any("/" in key or key == "research_hash" for key in request.versions):
            raise JobConflictError("Version pins are managed by the server")
        request = request.model_copy(
            update={"versions": request.versions | self._active_versions(scope)}
        )
        job = None if defer else self._request(policy.PIPELINE, {}, None)
        if job is not None:
            job.payload[policy.SOURCES_KEY] = [s.model_dump(mode="json") for s in request.sources]
        job_id = self._runs.create(run, request, job)
        return CreatedRun(run_id=run.run_id, job_id=job_id)

    def enqueue(
        self, scope: RunScope, stage: str, payload: dict[str, Any], work_key: str | None = None
    ) -> Enqueued:
        request = self._request(stage, payload, work_key)
        return Enqueued(run_id=scope.run_id, job_id=self._queue.enqueue(scope, request))

    def _request(self, stage: str, payload: dict[str, Any], work_key: str | None) -> JobRequest:
        _check_payload(payload)
        if stage == policy.PIPELINE:
            selected = [s for s in self._stages if s not in policy.MANUAL_STAGES]
            if not selected:
                raise UnknownStageError
            payload = dict(payload, **{policy.STAGES_KEY: selected})
        elif stage not in self._stages:
            raise UnknownStageError
        return JobRequest(
            kind=stage,
            work_key=work_key or str(uuid4()),
            payload=payload,
            max_attempts=self._max_attempts,
        )

    def require_run(self, scope: RunScope) -> None:
        if not self._runs.exists(scope):
            raise RunNotFoundError

    def read(self, scope: RunScope) -> RunStatus:
        return self._runs.read(scope)

    def job(self, scope: OrganizationScope, job_id: UUID) -> JobStatus | None:
        return self._runs.find_job(scope, job_id)


def _check_payload(payload: dict[str, Any]) -> None:
    if {policy.STAGES_KEY, policy.SOURCES_KEY, "seeds"} & payload.keys():
        raise JobConflictError(
            "Stage options cannot override seeds, source bindings or pipeline order"
        )
