"""Tier: DAL · OpenAI-compatible structured calls with auditable retries and a run-local cache."""

import hashlib
import json
from collections.abc import Callable
from threading import BoundedSemaphore
from time import monotonic, sleep

import httpx
import structlog
from openai import APIConnectionError, APIError, APIStatusError, OpenAI
from pydantic import BaseModel

from orgmap.dal.gateways.llm.transport import InferenceTransport
from orgmap.dal.interfaces.llm import Admission, CallHistory, ModelFailure
from orgmap.shared.llm_config import ModelEndpoint, ModelSettings, Role
from orgmap.shared.models.llm import Attempt, CacheKey, Completion
from orgmap.shared.models.scope import RunScope
from orgmap.shared.tracing import Tracer

logger = structlog.get_logger()


def _cost(endpoint: ModelEndpoint, response: Completion | None) -> float | None:
    if (
        not response
        or response.input_tokens is None
        or response.output_tokens is None
        or endpoint.input_per_million is None
        or endpoint.output_per_million is None
    ):
        return None
    return (
        response.input_tokens * endpoint.input_per_million
        + response.output_tokens * endpoint.output_per_million
    ) / 1_000_000


def _retryable(error: APIError) -> bool:
    return isinstance(error, APIConnectionError) or (
        isinstance(error, APIStatusError)
        and (error.status_code in {408, 409, 429} or error.status_code >= 500)
    )


class StructuredClient:
    def __init__(
        self,
        settings: ModelSettings,
        history: CallHistory,
        tracer: Tracer,
        admission: Admission,
        before_request: Callable[[], None] | None = None,
    ) -> None:
        self.admission = admission
        self.before_request = before_request
        self.settings = settings
        self.history = history
        self.tracer = tracer
        self.slots = BoundedSemaphore(settings.parallelism)

    def _request(
        self, endpoint: ModelEndpoint, role: Role, system: str, content: str, schema: dict
    ) -> Completion:
        # SDK retries would be invisible to the cost ledger. Own them one level above.
        reasoning: dict[str, object] = (
            {"thinking": {"type": "disabled"}} if role == "extractor" else {}
        )
        if role == "researcher":
            reasoning = {"reasoning_effort": "high"}
        if self.settings.provider_hints is False or (
            self.settings.provider_hints is None and endpoint.gemma
        ):
            reasoning = {}
        transport = InferenceTransport(self.settings, endpoint, self.admission)
        with (
            self.slots,
            OpenAI(
                base_url=endpoint.base_url,
                api_key=endpoint.api_key.get_secret_value(),
                timeout=self.settings.timeout_s,
                max_retries=0,
                http_client=httpx.Client(transport=transport, timeout=self.settings.timeout_s),
            ) as client,
        ):
            result = client.chat.completions.create(
                model=endpoint.model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": content},
                ],
                response_format={
                    "type": "json_schema",
                    "json_schema": {"name": "response", "schema": schema},
                },
                extra_body=reasoning,
            )
            return Completion(
                content=(result.choices[0].message.content or "") if result.choices else "",
                input_tokens=result.usage.prompt_tokens if result.usage else None,
                output_tokens=result.usage.completion_tokens if result.usage else None,
            )

    def complete[T: BaseModel](
        self,
        scope: RunScope,
        *,
        role: Role,
        purpose: str,
        prompt_version: str,
        system: str,
        content: str,
        output: type[T],
        validate: Callable[[T], None] | None = None,
    ) -> T:
        endpoint = self.settings.require(role)
        schema = output.model_json_schema()
        inputs = json.dumps(
            [endpoint.base_url, role, purpose, system, content, schema], sort_keys=True
        )
        key = CacheKey(
            model=endpoint.model,
            prompt_version=prompt_version,
            input_hash=hashlib.sha256(inputs.encode()).hexdigest(),
        )

        def parse(raw: str) -> T:
            result = output.model_validate_json(raw)
            if validate:
                validate(result)
            return result

        cached = self.history.lookup(scope, key)
        if cached is not None:
            logger.info("llm_cache", outcome="hit")
            return parse(cached)
        return self._attempts(
            scope,
            key,
            purpose,
            endpoint,
            lambda: self._request(endpoint, role, system, content, schema),
            parse,
        )

    def _attempts[T: BaseModel](
        self,
        scope: RunScope,
        key: CacheKey,
        purpose: str,
        endpoint: ModelEndpoint,
        request: Callable[[], Completion],
        parse: Callable[[str], T],
    ) -> T:
        invalid = 0
        transient = 0
        while True:
            if self.before_request:
                self.before_request()
            with self.tracer.span(f"llm.{purpose}") as trace_id:
                start = monotonic()
                error = None
                response = None
                try:
                    response = request()
                    return parse(response.content)
                except APIError as exc:
                    if isinstance(exc.__cause__, ModelFailure):
                        error = type(exc.__cause__).__name__
                        raise exc.__cause__ from None
                    transient += 1
                    error = type(exc).__name__
                    if not _retryable(exc) or transient >= self.settings.attempts:
                        raise ModelFailure(error) from None
                except ValueError:
                    invalid += 1
                    error = "invalid_output"
                    if invalid > 1:
                        raise ModelFailure(error) from None
                finally:
                    elapsed = round((monotonic() - start) * 1000)
                    if (
                        response
                        and response.input_tokens is not None
                        and response.output_tokens is not None
                    ):
                        self.tracer.model_usage(
                            endpoint.model,
                            response.input_tokens,
                            response.output_tokens,
                            _cost(endpoint, response),
                        )
                    self.history.record(
                        scope,
                        Attempt(
                            key=key,
                            purpose=purpose,
                            latency_ms=elapsed,
                            trace_id=trace_id,
                            response=response,
                            cost=_cost(endpoint, response),
                            error=error,
                        ),
                    )
                    logger.info(
                        "llm_call",
                        duration_ms=elapsed,
                        attempt=invalid + transient + int(not error),
                        outcome=error or "success",
                    )
            logger.warning("llm_retry", reason_code=error)
            sleep(self.settings.backoff_s * 2 ** max(transient - 1, 0))
