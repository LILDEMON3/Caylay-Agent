"""Tier: Cross-cutting · Audit each provider attempt separately from its cache key."""

from pydantic import BaseModel


class CacheKey(BaseModel):
    model: str
    prompt_version: str
    input_hash: str


class Completion(BaseModel):
    content: str
    input_tokens: int | None = None
    output_tokens: int | None = None


class Attempt(BaseModel):
    key: CacheKey
    purpose: str
    latency_ms: int
    trace_id: str | None
    response: Completion | None
    cost: float | None
    error: str | None
