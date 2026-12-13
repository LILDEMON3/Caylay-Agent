"""Tier: DAL · Measure the actual outbound chat, including library-generated tools."""

import json
from collections.abc import Callable
from dataclasses import dataclass

import httpx

from orgmap.dal.interfaces.llm import ContextOverflow, ModelFailure
from orgmap.shared import inference_constants as limits
from orgmap.shared.agent_config.prompts.context import DELEGATE_HINT
from orgmap.shared.agent_config.tools.helpers import INVESTIGATE
from orgmap.shared.llm_config import ContextPolicy, ModelEndpoint
from orgmap.shared.models.research import Data


@dataclass(frozen=True)
class Size:
    tokens: int
    window: int


class ByteCounter:
    def __init__(self, policy: ContextPolicy) -> None:
        self.policy = policy

    def count(self, payload: Data) -> Size:
        return Size(len(json.dumps(payload, ensure_ascii=False).encode()), self.policy.window)

    def text(self, value: str) -> int:
        return len(value.encode())

    def chat(self, body: Data) -> Size:
        payload: Data = {
            k: body[k] for k in ("messages", "tools", "chat_template_kwargs") if k in body
        }
        return self.count(payload)


class ServerCounter(ByteCounter):
    def __init__(self, endpoint: ModelEndpoint, policy: ContextPolicy, timeout: float) -> None:
        super().__init__(policy)
        self.endpoint, self.timeout = endpoint, timeout

    def text(self, value: str) -> int:
        return self.count({"prompt": value}).tokens

    def count(self, payload: Data) -> Size:
        url = httpx.URL(self.endpoint.base_url).copy_with(path=self.policy.tokenizer_path)
        try:
            response = httpx.post(
                url,
                json={"model": self.endpoint.model, **payload},
                headers={"Authorization": f"Bearer {self.endpoint.api_key.get_secret_value()}"},
                timeout=self.timeout,
                follow_redirects=False,
            )
            response.raise_for_status()
            result = response.json()
            count = int(result["count"])
            window = min(self.policy.window, int(result.get("max_model_len") or self.policy.window))
            if count < 0 or window <= 0:
                raise ValueError
            return Size(count, window)
        except (ValueError, TypeError, KeyError, httpx.HTTPError):
            raise ModelFailure("Cannot measure the request with the configured tokenizer") from None


def token_counter(endpoint: ModelEndpoint, policy: ContextPolicy, timeout: float) -> ByteCounter:
    if policy.tokenizer == "server" or (policy.tokenizer == "auto" and endpoint.gemma):
        return ServerCounter(endpoint, policy, timeout)
    return ByteCounter(policy)


class ContextGuard:
    def __init__(self, policy: ContextPolicy, counter: ByteCounter) -> None:
        self.policy, self.counter = policy, counter

    def prepare(self, body: Data) -> None:
        # Structured output grammar is separate from the chat template. Budget it too.
        schema = body.get("response_format")
        overhead = limits.TEMPLATE_MARGIN + (
            self.counter.text(json.dumps(schema, ensure_ascii=False)) if schema else 0
        )
        key = "max_completion_tokens" if "max_completion_tokens" in body else "max_tokens"
        body[key] = min(body.get(key) or self.policy.output, self.policy.output)
        # Avoid handing a multi-megabyte tool response to the tokenizer itself.
        for message in body["messages"]:
            if message["role"] == "tool" and isinstance(message["content"], str):
                raw = message["content"].encode()
                if len(raw) > self.policy.window:
                    message["content"] = (
                        raw[: self.policy.target].decode(errors="ignore") + "\n" + limits.SHORTENED
                    )
        measured = self.counter.chat(body)
        available = measured.window - body[key] - overhead
        if available <= 0:
            raise ContextOverflow("Output reserve and schema exceed model capacity")
        target = min(self.policy.target, available)
        messages = body["messages"]
        names = {tool.get("function", {}).get("name") for tool in body.get("tools", [])}
        if INVESTIGATE in names and measured.tokens >= available * self.policy.delegate_at:
            for msg in messages:
                if msg["role"] == "system" and isinstance(msg["content"], str):
                    msg["content"] += "\n" + DELEGATE_HINT
                    measured = self.counter.chat(body)
                    break
        if measured.tokens >= available * self.policy.compact_at:
            measured = compact(messages, target, measured, lambda: self.counter.chat(body))
        if measured.tokens > min(available, measured.window - body[key] - overhead):
            raise ContextOverflow("Prompt exceeds the input budget after reserving output")


def compact(messages: list[Data], target: int, measured: Size, recount: Callable[[], Size]) -> Size:
    """Retain call/result pairing, the assignment and the newest observations. Never cut a verdict."""
    results = [m for m in messages if m["role"] == "tool"]
    if not results or measured.tokens <= target:
        return measured
    # Remove older blocks in batches to avoid one tokenizer round trip per tool.
    while len(results) > 1 and measured.tokens > target:
        middle = len(results) // 2
        for msg in results[:middle]:
            msg["content"] = limits.OMITTED
        results = results[middle:]
        measured = recount()
    if measured.tokens > target and isinstance(results[0]["content"], str):
        text = results[0]["content"]
        if len(text.encode()) > target // 2:
            prefix = text.encode()[: target // 2].decode(errors="ignore")
            results[0]["content"] = prefix + "\n" + limits.SHORTENED
            measured = recount()
    return measured
