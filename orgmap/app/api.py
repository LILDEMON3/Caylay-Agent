"""Tier: Composition root · Wire API dependencies and dispose pools at shutdown."""

from collections.abc import AsyncIterator
from contextlib import ExitStack, asynccontextmanager

from fastapi import Depends, FastAPI
from sqlalchemy.exc import SQLAlchemyError

from orgmap.app.container import open_runtime_databases
from orgmap.app.runtime import pipeline_service
from orgmap.app.stages import handlers, routers
from orgmap.app.tracing import get_tracer
from orgmap.bl.pipeline.service import Traces
from orgmap.dal.gateways.opik.exporter import OpikExporter
from orgmap.presentation.api.auth import organization
from orgmap.presentation.api.errors import configure_errors
from orgmap.presentation.api.runs import router
from orgmap.presentation.api.traces import router as trace_router
from orgmap.shared.auth import ApiKeys
from orgmap.shared.config import load_settings
from orgmap.shared.constants import ApiDefaults
from orgmap.shared.logging import configure_logging


def create_app() -> FastAPI:
    settings = load_settings()
    configure_logging(settings.log_level, allow_transcripts=settings.log_transcripts)
    keys = ApiKeys(settings.api_keys_file)
    with ExitStack() as startup:
        db = startup.enter_context(open_runtime_databases(settings))

        @asynccontextmanager
        async def lifetime(app: FastAPI) -> AsyncIterator[None]:
            with resources:
                yield

        app = FastAPI(title=ApiDefaults.TITLE, lifespan=lifetime)
        app.state.keys = keys
        app.state.tracer = get_tracer(settings)
        app.state.pipeline = pipeline_service(db, settings, handlers(db, settings))
        configure_errors(app, (SQLAlchemyError,))
        app.include_router(router, prefix=ApiDefaults.PREFIX)
        tracer = app.state.tracer
        traces = Traces(tracer.reader if isinstance(tracer, OpikExporter) else None)
        app.include_router(trace_router(traces), prefix=ApiDefaults.PREFIX)
        for stage_router in routers(db, settings):
            app.include_router(
                stage_router, prefix=ApiDefaults.PREFIX, dependencies=[Depends(organization)]
            )
        resources = startup.pop_all()
        return app
