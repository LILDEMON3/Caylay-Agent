"""Tier: Composition root · Stop taking new jobs on termination and drain current work."""

import signal
from threading import Event
from types import FrameType
from uuid import uuid4

from orgmap.app.container import open_runtime_databases
from orgmap.app.stages import handlers
from orgmap.app.tracing import get_tracer
from orgmap.bl.pipeline.worker import Worker
from orgmap.dal.repositories.postgres.queue import PostgresQueue
from orgmap.shared.config import load_settings
from orgmap.shared.logging import configure_logging


def main() -> None:
    settings = load_settings()
    configure_logging(settings.log_level, allow_transcripts=settings.log_transcripts)
    stop = Event()

    def shutdown(signum: int, frame: FrameType | None) -> None:
        stop.set()

    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)
    with open_runtime_databases(settings) as db:
        worker = Worker(
            PostgresQueue(db),
            settings.worker,
            handlers(db, settings),
            get_tracer(settings),
            str(uuid4()),
        )
        worker.serve(stop)


if __name__ == "__main__":
    main()
