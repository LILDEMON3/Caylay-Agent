"""Tier: DAL · Stage 7 constructs the agent graph through injected capabilities."""

from contextlib import AbstractAsyncContextManager
from typing import Protocol

from deepagents.backends.protocol import BackendFactory  # type: ignore[import-untyped]
from langchain_core.language_models import BaseChatModel
from langchain_core.tools import BaseTool
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.store.base import BaseStore

from orgmap.shared.models.scope import RunScope


class Threads(Protocol):
    def open(
        self, scope: RunScope, digest: str
    ) -> AbstractAsyncContextManager[tuple[BaseCheckpointSaver, BaseStore]]: ...


class AgentGateway(Protocol):
    def context_policy(self) -> dict: ...
    async def report_fits(self, report: str) -> bool: ...
    def rates(self) -> tuple[float | None, float | None]: ...
    def chat(self) -> BaseChatModel: ...
    def backend(self, skills: dict[str, str]) -> BackendFactory: ...
    async def tools(self, scope: RunScope) -> list[BaseTool]: ...
