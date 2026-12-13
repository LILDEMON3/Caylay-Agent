"""Tier: DAL · Use Opik REST through the exporter's configured SDK client."""

import json
from typing import TYPE_CHECKING
from uuid import UUID

from orgmap.shared.constants import TraceDefaults
from orgmap.shared.models.scope import RunScope
from orgmap.shared.models.traces import Operation, TracePage

if TYPE_CHECKING:
    from opik.rest_api.client import OpikApi


def matches(scope: RunScope, metadata: object) -> bool:
    return isinstance(metadata, dict) and all(
        metadata.get(k) == v for k, v in scope.model_dump(mode="json").items()
    )


def following(page: int, total: int | None, length: int) -> int | None:
    size = TraceDefaults.PAGE_SIZE
    more = page * size < total if total is not None else length == size
    return page + 1 if more else None


class OpikReader:
    def __init__(self, api: "OpikApi", project: str) -> None:
        self.api = api
        self.project = project

    def history(self, scope: RunScope, page: int) -> TracePage:
        filters = [
            dict(field="metadata", key=k, operator="=", value=v)
            for k, v in scope.model_dump(mode="json").items()
        ]
        result = self.api.traces.get_traces_by_project(
            project_name=self.project,
            page=page,
            size=TraceDefaults.PAGE_SIZE,
            filters=json.dumps(filters),
            strip_attachments=True,
        )
        rows = result.content or []
        return TracePage(
            items=[Operation.model_validate(t) for t in rows if matches(scope, t.metadata)],
            next_page=following(page, result.total, len(rows)),
        )

    def detail(self, scope: RunScope, trace_id: UUID, page: int) -> TracePage | None:
        from opik.rest_api.core.api_error import ApiError

        try:
            trace = self.api.traces.get_trace_by_id(str(trace_id), strip_attachments=True)
        except ApiError as exc:
            if exc.status_code == 404:
                return None
            raise
        if trace.id != str(trace_id) or not matches(scope, trace.metadata):
            return None
        result = self.api.spans.get_spans_by_project(
            project_name=self.project,
            trace_id=trace.id,
            page=page,
            size=TraceDefaults.PAGE_SIZE,
            strip_attachments=True,
        )
        rows = result.content or []
        return TracePage(
            root=Operation.model_validate(trace),
            items=[Operation.model_validate(s) for s in rows if s.trace_id == trace.id],
            next_page=following(page, result.total, len(rows)),
        )
