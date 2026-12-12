"""Tier: Presentation · Read only the workspace for the authenticated run."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from orgmap.bl.ingestion import service
from orgmap.presentation.api.auth import RunDep
from orgmap.shared import ingestion_constants as defaults
from orgmap.shared.errors import ConfigurationError
from orgmap.shared.models.ingestion import Account, Batch, Conversation, Progress, Segment, Source

Limit = Annotated[int, Query(ge=1, le=defaults.MAX_PAGE_SIZE)]
Offset = Annotated[int, Query(ge=0)]
Radius = Annotated[int, Query(ge=0, le=defaults.MAX_CONTEXT)]


def router(ingestion: service.IngestionService) -> APIRouter:
    routes = APIRouter(prefix="/{organization_id}/runs/{run_id}", tags=["Ingestion"])

    @routes.post("/sources")
    def register(scope: RunDep, source: Source) -> Source:
        try:
            return ingestion.add_source(scope, source)
        except ConfigurationError as exc:
            raise HTTPException(422, str(exc)) from None
        except service.SourceError as exc:
            raise HTTPException(409, str(exc)) from None

    @routes.get("/sources")
    def sources(scope: RunDep) -> list[Source]:
        return ingestion.sources(scope)

    @routes.get("/sync/status")
    def progress(scope: RunDep, offset: Offset = 0, limit: Limit = defaults.PAGE_SIZE) -> Progress:
        return ingestion.status(scope, offset, limit)

    @routes.get("/query-batches")
    def batches(
        scope: RunDep, offset: Offset = 0, limit: Limit = defaults.PAGE_SIZE
    ) -> list[Batch]:
        return ingestion.batches(scope, offset, limit)

    @routes.get("/accounts")
    def accounts(
        scope: RunDep, offset: Offset = 0, limit: Limit = defaults.PAGE_SIZE
    ) -> list[Account]:
        return ingestion.accounts(scope, offset, limit)

    @routes.get("/sessions/{conversation_id:path}")
    def session(scope: RunDep, conversation_id: str) -> Conversation:
        result = ingestion.session(scope, conversation_id)
        if not result:
            raise HTTPException(404, "Unknown conversation")
        return result

    @routes.get("/messages/{msg_id:path}")
    def messages(scope: RunDep, msg_id: str, radius: Radius = defaults.CONTEXT) -> list[Segment]:
        result = ingestion.messages(scope, msg_id, radius)
        if not result:
            raise HTTPException(404, "Unknown segment")
        return result

    return routes
