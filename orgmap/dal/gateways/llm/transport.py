"""Tier: DAL · Apply the same admission policy to SDK calls, LangGraph and summarization."""

import asyncio
import json
from threading import Event

import httpx

from orgmap.dal.gateways.llm.context import ContextGuard, token_counter
from orgmap.dal.interfaces.llm import Admission, ModelFailure
from orgmap.shared import inference_constants as limits
from orgmap.shared.llm_config import ModelEndpoint, ModelSettings


class InferenceTransport(httpx.BaseTransport, httpx.AsyncBaseTransport):
    def __init__(
        self, settings: ModelSettings, endpoint: ModelEndpoint, admission: Admission
    ) -> None:
        self.settings, self.admission = settings, admission
        self.guard = ContextGuard(
            settings.context, token_counter(endpoint, settings.context, settings.timeout_s)
        )

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        return self._send(request, Event())

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        # The worker owns the database session until the upstream response is fully read,
        # even if the LangGraph task is cancelled mid-request.
        await request.aread()
        cancelled = Event()
        try:
            return await asyncio.to_thread(self._send, request, cancelled)
        finally:
            cancelled.set()

    def _send(self, request: httpx.Request, cancelled: Event) -> httpx.Response:
        if not request.url.path.endswith("/chat/completions"):
            raise ModelFailure("Inference requires the chat completions API")
        body = json.loads(request.read())
        with self.admission.acquire(self.settings.timeout_s):
            if cancelled.is_set():
                raise ModelFailure("Inference cancelled while waiting")
            self.guard.prepare(body)
            headers = request.headers.copy()
            headers.pop("content-length", None)
            forwarded = httpx.Request(
                request.method,
                request.url,
                headers=headers,
                json=body,
                extensions=request.extensions,
            )
            if cancelled.is_set():
                raise ModelFailure("Inference cancelled before dispatch")
            with httpx.HTTPTransport() as upstream:
                response = upstream.handle_request(forwarded)
                try:
                    # Buffer bounded output, including any SDK stream, before releasing the slot.
                    assert isinstance(response.stream, httpx.SyncByteStream)
                    raw = b"".join(response.stream)
                finally:
                    response.close()
            if response.status_code in limits.OVERLOAD:
                delay = response.headers.get("retry-after", "")
                seconds = (
                    int(delay) if delay.isdecimal() and len(delay) < 10 else self.settings.backoff_s
                )
                # Withhold the affected slot across both legs while the server recovers.
                cancelled.wait(min(limits.MAX_COOLDOWN, max(self.settings.backoff_s, seconds)))
            return httpx.Response(
                response.status_code, headers=response.headers, stream=httpx.ByteStream(raw)
            )
