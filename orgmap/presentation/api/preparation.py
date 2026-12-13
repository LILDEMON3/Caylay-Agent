"""Tier: Presentation · Stage 2 · Inspect the queue and its deterministic rendering."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from orgmap.bl.preparation.service import PreparationService
from orgmap.presentation.api.scope import RunDep
from orgmap.shared import preparation_constants as defaults
from orgmap.shared.errors import ConfigurationError
from orgmap.shared.models.preparation import Metadata, PairPage, PairRequest, QueueEntry, Rendered


def router(preparation: PreparationService) -> APIRouter:
    routes = APIRouter(prefix="/{organization_id}/runs/{run_id}", tags=["Preparation"])

    @routes.get("/extraction-queue")
    def queue(
        scope: RunDep,
        offset: Annotated[int, Query(ge=0)] = 0,
        limit: Annotated[int, Query(ge=1, le=defaults.MAX_PREVIEW)] = defaults.PREVIEW,
    ) -> list[QueueEntry]:
        return preparation.queue(scope, offset, limit)

    @routes.get("/conversation-meta/{conversation_id:path}")
    def metadata(scope: RunDep, conversation_id: str) -> Metadata:
        result = preparation.metadata(scope, conversation_id)
        if not result:
            raise HTTPException(404, "Unknown conversation or preparation incomplete")
        return result

    @routes.get("/rendered/{conversation_id:path}")
    def render(scope: RunDep, conversation_id: str) -> Rendered:
        result = preparation.render(scope, conversation_id)
        if not result:
            raise HTTPException(404, "No prepared rendering for this conversation")
        return result

    @routes.get("/pair-timeline")
    def pair(scope: RunDep, request: Annotated[PairRequest, Query()]) -> PairPage:
        try:
            return preparation.pair(scope, **request.model_dump())
        except ConfigurationError as exc:
            raise HTTPException(422, str(exc)) from None

    return routes
