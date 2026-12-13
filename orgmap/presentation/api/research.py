"""Tier: Presentation · Stage 7 keeps manual inspections on the agent service path."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from pydantic import ValidationError

from orgmap.bl.research.service import ResearchError, ResearchService
from orgmap.shared.constants import EVIDENCE_SEARCH_LIMIT
from orgmap.shared.models.research import Data, EvidenceSet, Result

from .scope import ClientDep, RunDep


def router(service: ResearchService) -> APIRouter:
    routes = APIRouter(prefix="/{organization_id}/runs/{run_id}", tags=["Research"])

    @routes.get("/tools")
    def schemas(scope: RunDep) -> Data:
        return {
            name: {
                "description": tool.description,
                "input": tool.schema.model_json_schema(),
                "output": Result.model_json_schema(),
            }
            for name, tool in service.tools.items()
        }

    def invoke(scope: RunDep, client: ClientDep, tool_name: str, data: Data) -> Result:
        try:
            if tool_name not in service.tools:
                raise HTTPException(404, "Unknown research tool")
            service.initialize(scope)
            return service.call(scope, "http:" + client, tool_name, data)
        except ResearchError as exc:
            raise HTTPException(422, str(exc)) from exc
        except ValidationError as exc:
            raise HTTPException(
                422, exc.errors(include_input=False, include_context=False, include_url=False)
            ) from exc

    routes.add_api_route("/tools/{tool_name}", invoke, methods=["POST"])

    @routes.get("/evidence/{dataset}")
    def evidence(
        scope: RunDep,
        dataset: EvidenceSet,
        q: Annotated[str, Query(max_length=EVIDENCE_SEARCH_LIMIT)] = "",
        offset: Annotated[int, Query(ge=0)] = 0,
    ) -> Result:
        """Read one page without initializing the workspace or starting agent work."""
        return service.evidence(scope, dataset, q, offset)

    @routes.get("/board")
    def messages(
        scope: RunDep, offset: Annotated[int, Query(ge=0)] = 0, kind: str | None = None
    ) -> Result:
        return service.messages(scope, kind, offset)

    @routes.get("/investigations")
    def investigations(
        scope: RunDep, item_id: str | None = None, offset: Annotated[int, Query(ge=0)] = 0
    ) -> Result:
        return service.investigations(scope, item_id, offset)

    @routes.get("/expansion-rounds")
    def rounds(scope: RunDep) -> Result:
        return service.expansion_rounds(scope)

    @routes.get("/findings")
    def findings(
        scope: RunDep,
        client: ClientDep,
        person_id: str | None = None,
        kind: str | None = None,
        offset: int = 0,
    ) -> Result:
        return invoke(
            scope, client, "read_findings", dict(person_id=person_id, kind=kind, offset=offset)
        )

    return routes
