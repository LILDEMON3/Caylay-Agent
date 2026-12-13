"""Tier: BL · Renew ownership during slow calls and retry from durable checkpoints."""

from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from datetime import timedelta
from threading import Event, Thread
from time import monotonic
from typing import Any

import structlog

from orgmap.dal.interfaces.queue import WorkerQueue
from orgmap.shared.constants import QueueDefaults as policy
from orgmap.shared.errors import LeaseLostError, PauseRequested, UnknownStageError
from orgmap.shared.jobs import QueueSettings
from orgmap.shared.logging import log_context
from orgmap.shared.models.jobs import JobLease
from orgmap.shared.models.scope import RunScope
from orgmap.shared.tracing import Tracer

type StageHandler = Callable[[RunScope, dict[str, Any]], None]

log = structlog.get_logger()


class Worker:
    def __init__(
        self,
        queue: WorkerQueue,
        settings: QueueSettings,
        handlers: Mapping[str, StageHandler],
        tracer: Tracer,
        worker_id: str,
    ) -> None:
        self._queue = queue
        self._settings = settings
        self._handlers = handlers
        self._tracer = tracer
        self._worker_id = worker_id
        self._ttl = timedelta(seconds=settings.lease_s)

    def serve(self, stop: Event) -> None:
        """Give each active organization one turn, isolating per-route outages."""
        while not stop.is_set():
            try:
                scopes = self._queue.active(self._settings.env)
            except Exception as exc:
                log.error("worker.discovery_failed", error_type=type(exc).__name__)
                stop.wait(self._settings.poll_s)
                continue
            busy = False
            for scope in scopes:
                if stop.is_set():
                    return
                with log_context(scope):
                    try:
                        lease = self._queue.claim(scope, self._worker_id, self._ttl)
                        if lease:
                            busy = True
                            self._perform(lease)
                    except Exception as exc:
                        log.error("worker.route_failed", error_type=type(exc).__name__)
            if not busy:
                stop.wait(self._settings.poll_s)

    def _perform(self, lease: JobLease) -> None:
        with log_context(lease.scope, job_id=lease.job_id, stage=lease.kind):
            log.info("job.claimed", attempt=lease.attempts)
            try:
                with self._heartbeat(lease) as lost, self._queue.executing(lease):
                    with self._tracer.span("job." + lease.kind) as trace_id:
                        if trace_id:
                            self._queue.record_trace(lease, trace_id)
                        self._dispatch(lease, lost, trace_id)
            except PauseRequested:
                recorded = self._queue.pause(lease)
                if recorded:
                    log.info("job.awaiting_review")
            except LeaseLostError:
                log.warning("job.lease_lost")
                return
            except Exception as exc:
                recorded = self._failed(lease, type(exc).__name__)
            else:
                recorded = self._queue.complete(lease)
                if recorded:
                    log.info("job.completed")
            if not recorded:
                log.warning("job.lease_lost")

    def _dispatch(self, lease: JobLease, lost: Event, trace_id: str | None) -> None:
        payload = lease.payload.copy()
        stages = payload.pop(policy.STAGES_KEY) if lease.kind == policy.PIPELINE else [lease.kind]
        completed = self._queue.completed_stages(lease)
        for stage in stages:
            if lost.is_set():
                raise LeaseLostError
            with log_context(lease.scope, job_id=lease.job_id, stage=stage, trace_id=trace_id):
                if stage in completed:
                    log.info("stage.resumed")
                    continue
                self._stage(lease, stage, payload)

    def _stage(self, lease: JobLease, stage: str, payload: dict[str, Any]) -> None:
        start = monotonic()
        self._queue.progress(lease, stage, "running")
        log.info("stage.started")
        try:
            handler = self._handlers.get(stage)
            if handler is None:
                raise UnknownStageError
            with self._tracer.span(stage):
                handler(lease.scope, payload.copy())
        except PauseRequested:
            self._queue.progress(lease, stage, "paused")
            raise
        except LeaseLostError:
            raise
        except Exception:
            self._queue.progress(lease, stage, "failed")
            raise
        self._queue.progress(lease, stage, "succeeded")
        log.info("stage.completed", duration_ms=round((monotonic() - start) * 1000))

    def _failed(self, lease: JobLease, code: str) -> bool:
        delay = None
        if lease.attempts < lease.max_attempts:
            seconds = self._settings.retry_base_s * 2 ** (lease.attempts - 1)
            delay = timedelta(seconds=min(seconds, self._settings.retry_cap_s))
            log.warning("job.retry", attempt=lease.attempts, error_type=code)
        else:
            log.error("job.failed", attempt=lease.attempts, error_type=code)
        return self._queue.fail(lease, code, delay)

    @contextmanager
    def _heartbeat(self, lease: JobLease) -> Iterator[Event]:
        done, lost = Event(), Event()

        def renew() -> None:
            with log_context(lease.scope, job_id=lease.job_id):
                while not done.wait(self._settings.lease_s / policy.RENEWALS_PER_LEASE):
                    try:
                        if self._queue.renew(lease, self._ttl):
                            continue
                    except Exception as exc:
                        log.error("job.renew_failed", error_type=type(exc).__name__)
                    lost.set()
                    return

        thread = Thread(target=renew, daemon=True)
        thread.start()
        try:
            yield lost
            if lost.is_set():
                raise LeaseLostError
        finally:
            done.set()
            thread.join()
