"""Tier: Presentation · Expose the same published revision to human and chart clients."""

from uuid import UUID

from fastapi import APIRouter, HTTPException

from orgmap.bl.assembly.service import (
    InvalidCorrection,
    LegacySnapshot,
    ResultMissing,
    Results,
    StaleSnapshot,
)
from orgmap.presentation.api.scope import RunDep
from orgmap.shared.models.extraction import Catalog
from orgmap.shared.models.results import Card, Correction, Flag, Snapshot, Tree


def router(service: Results) -> APIRouter:
    api = APIRouter(prefix="/{organization_id}/runs/{run_id}", tags=["Results"])

    def current(scope: RunDep, snapshot_id: UUID | None = None) -> Snapshot:
        try:
            return service.current(scope, snapshot_id)
        except ResultMissing as exc:
            raise HTTPException(404, "No published result") from exc

    @api.get("/tree")
    def tree(scope: RunDep) -> Tree:
        return current(scope).tree

    @api.get("/vocabulary")
    def vocabulary(scope: RunDep) -> Catalog | None:
        return service.vocabulary(scope)

    @api.get("/flags")
    def flags(scope: RunDep, snapshot_id: UUID | None = None) -> list[Flag]:
        return current(scope, snapshot_id).flags

    @api.get("/persons/{person_id:path}")
    def person(scope: RunDep, person_id: str, snapshot_id: UUID | None = None) -> Card:
        card = current(scope, snapshot_id).cards.get(person_id)
        if card is None:
            raise HTTPException(404, "Unknown person")
        return card

    @api.post("/corrections")
    def correct(scope: RunDep, change: Correction) -> Tree:
        try:
            return service.correct(scope, change)
        except ResultMissing as exc:
            raise HTTPException(404, "No published result") from exc
        except StaleSnapshot as exc:
            raise HTTPException(409, "Refresh the tree and inspect intervening changes") from exc
        except LegacySnapshot as exc:
            raise HTTPException(
                409, "Run research and assembly with chart support before editing this revision"
            ) from exc
        except InvalidCorrection as exc:
            raise HTTPException(
                422, "Check person, manager, reporting cycles and cited evidence"
            ) from exc

    return api
