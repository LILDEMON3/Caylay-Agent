"""Tier: DAL · Operator-configured, bounded HTTPS POST adapters with per-reader pacing."""

import json
from collections.abc import Iterable, Iterator
from time import monotonic, sleep
from typing import Any

import httpx
import structlog
from tenacity import Retrying, retry_if_exception_type, stop_after_attempt, wait_random_exponential

from orgmap.dal.gateways.sources.constants import RETRY_STATUSES
from orgmap.dal.interfaces.ingestion import SourceError
from orgmap.shared.models.ingestion import IngestionSettings, Page, Source, SyncPlan, Transcript
from orgmap.shared.models.scope import RunScope

log = structlog.get_logger()


class RetryableResponse(SourceError):
    """Only transient errors should consume a retry."""


class HttpReader:
    def __init__(self, scope: RunScope, source: Source, settings: IngestionSettings) -> None:
        try:
            resources = settings.http[scope.organization_id][scope.env][source.kind]
            self.resource = resources[source.resource]
        except KeyError:
            raise SourceError("Unconfigured HTTP resource for this scope") from None
        self.settings = settings
        self.next_request = 0.0

    def _request(self, client: httpx.Client, params: dict[str, Any]) -> str:
        sleep(max(0.0, self.next_request - monotonic()))
        self.next_request = monotonic() + 1 / self.settings.requests_per_second
        headers = {}
        if self.resource.bearer:
            headers["Authorization"] = f"Bearer {self.resource.bearer.get_secret_value()}"
        with client.stream("POST", self.resource.url, json=params, headers=headers) as response:
            if response.status_code in RETRY_STATUSES:
                delay = response.headers.get("Retry-After")
                if delay and delay.isdecimal():
                    self.next_request = max(self.next_request, monotonic() + int(delay))
                raise RetryableResponse(f"Retryable HTTP status {response.status_code}")
            if not response.is_success:
                raise SourceError(f"Source HTTP status {response.status_code}")
            body = bytearray()
            for chunk in response.iter_bytes():
                if len(body) + len(chunk) > self.settings.max_response_bytes:
                    raise SourceError("Source response exceeds byte limit")
                body.extend(chunk)
            return body.decode("utf-8")

    def _post(self, client: httpx.Client, params: dict[str, Any]) -> str:
        retrying = Retrying(
            reraise=True,
            stop=stop_after_attempt(self.settings.attempts),
            retry=retry_if_exception_type((httpx.TransportError, RetryableResponse)),
            wait=wait_random_exponential(max=self.settings.max_backoff_s),
            before_sleep=lambda state: log.warning("source.retry", attempt=state.attempt_number),
        )
        for attempt in retrying:
            with attempt:
                start = monotonic()
                outcome = "failed"
                try:
                    body = self._request(client, params)
                    outcome = "received"
                    return body
                finally:
                    log.info(
                        "source.request",
                        outcome=outcome,
                        duration_ms=(monotonic() - start) * 1000,
                        attempt=attempt.retry_state.attempt_number,
                    )
        raise SourceError("No source attempts")


class CommunicationApiAdapter(HttpReader):
    def pages(self, accounts: list[str], cursor: str | None, plan: SyncPlan) -> Iterator[Page]:
        query = plan.model_dump(mode="json", include={"window_start", "window_end"})
        with httpx.Client(timeout=self.settings.timeout_s, trust_env=False) as client:
            while True:
                body = self._post(
                    client,
                    dict(query, account_ids=accounts, cursor=cursor, limit=self.settings.page_size),
                )
                document = json.loads(body)
                page = Page(
                    rows=document["rows"],
                    next_cursor=document.get("next_cursor"),
                    watermark=document.get("watermark"),
                    body=body,
                )
                yield page
                if page.next_cursor is None:
                    return
                cursor = page.next_cursor


class TranscriptApiAdapter(HttpReader):
    def read(self, requested: Iterable[str], cursor: str | None) -> Iterator[Transcript]:
        with httpx.Client(timeout=self.settings.timeout_s, trust_env=False) as client:
            for conversation_id in requested:
                body = self._post(client, {"conversation_id": conversation_id})
                try:
                    document = json.loads(body)
                except json.JSONDecodeError:
                    if body.lstrip().startswith(("[{", "{")):
                        raise SourceError("Invalid transcript document") from None
                    document = body
                if (
                    isinstance(document, dict)
                    and document.get("conversation_id", conversation_id) != conversation_id
                ):
                    raise SourceError("Transcript does not match requested conversation")
                yield Transcript(conversation_id=conversation_id, content=document, body=body)
