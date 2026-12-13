"""Tier: BL · Account for each chat attempt without copying private message text into logs."""

from collections.abc import Awaitable, Callable
from hashlib import sha256
from time import monotonic

from langchain.agents.middleware import ModelRequest, ModelResponse
from langchain_core.messages import AIMessage

from orgmap.dal.interfaces.research import ResearchStore
from orgmap.shared.models.scope import RunScope
from orgmap.shared.tracing import Tracer


class ModelAccounting:
    def __init__(
        self,
        scope: RunScope,
        store: ResearchStore,
        version: str,
        prices: tuple[float | None, float | None],
    ) -> None:
        self.scope, self.store, self.version, self.prices = scope, store, version, prices

    async def run(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
        actor: str,
        trace: str | None,
        tracer: Tracer,
    ) -> tuple[ModelResponse, int]:
        digest = sha256()
        for message in request.messages:
            digest.update(message.model_dump_json().encode())
        started = monotonic()
        failure = None
        prompt = completion = tokens = 0
        try:
            result = await handler(request)
            for msg in result.result:
                if isinstance(msg, AIMessage) and msg.usage_metadata:
                    prompt += msg.usage_metadata["input_tokens"]
                    completion += msg.usage_metadata["output_tokens"]
                    tokens += msg.usage_metadata["total_tokens"]
            return result, tokens
        except Exception as exc:
            failure = type(exc).__name__
            raise
        finally:
            rate_in, rate_out = self.prices
            cost = None
            if tokens and rate_in is not None and rate_out is not None:
                cost = (rate_in * prompt + rate_out * completion) / 1_000_000
            model = getattr(request.model, "model_name", type(request.model).__name__)
            if tokens:
                tracer.model_usage(model, prompt, completion, cost)
            with self.store.transaction(self.scope) as tx:
                tx.write(
                    "model_call",
                    run_id=str(self.scope.run_id),
                    purpose=actor,
                    model=model,
                    version=self.version,
                    digest=digest.hexdigest(),
                    prompt=prompt,
                    completion=completion,
                    latency=int((monotonic() - started) * 1000),
                    cost=cost,
                    error=failure,
                    trace=trace,
                )
