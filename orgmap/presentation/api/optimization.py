"""Tier: Presentation · The normal job endpoint tracks work while the trial retains its scores."""

from uuid import UUID

from fastapi import APIRouter, HTTPException

from orgmap.bl.feedback.service import ReviewError
from orgmap.bl.optimization.service import Trials
from orgmap.presentation.api.scope import OrganizationDep, PipelineDep
from orgmap.shared.models.optimization import Optimization, Optimize, Submitted


def router(trials: Trials) -> APIRouter:
    api = APIRouter(prefix="/{organization_id}/optimize", tags=["Optimization"])

    @api.post("", status_code=202)
    def begin(scope: OrganizationDep, request: Optimize, pipeline: PipelineDep) -> Submitted:
        try:
            return trials.submit(scope, request, pipeline)
        except ReviewError as exc:
            raise HTTPException(409, str(exc)) from exc

    @api.get("/{opt_id}")
    def history(scope: OrganizationDep, opt_id: UUID) -> Optimization:
        try:
            return trials.get(scope, opt_id)
        except ReviewError as exc:
            raise HTTPException(404, str(exc)) from exc

    return api
