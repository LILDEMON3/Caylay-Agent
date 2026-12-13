"""Tier: DAL · Keep provider credentials and cache persistence outside business services."""

from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Protocol

from pydantic import BaseModel

from orgmap.shared.llm_config import Role
from orgmap.shared.models.llm import Attempt, CacheKey
from orgmap.shared.models.scope import RunScope


class ModelFailure(Exception):
    """Safe to report without serializing a provider exception containing transcript data."""


class ContextOverflow(ModelFailure):
    """An indivisible request must be split by its producer before inference."""


class LLMClient(Protocol):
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
    ) -> T: ...


class CallHistory(Protocol):
    def lookup(self, scope: RunScope, key: CacheKey) -> str | None: ...
    def record(self, scope: RunScope, call: Attempt) -> None: ...


class Admission(Protocol):
    def acquire(self, timeout: float) -> AbstractContextManager[None]: ...
