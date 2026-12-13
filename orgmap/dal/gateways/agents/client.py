"""Tier: DAL · High reasoning chat and optional fixed read-only MCP summaries."""

import asyncio

import httpx
from deepagents.backends.protocol import BackendFactory  # type: ignore[import-untyped]
from langchain_core.language_models import BaseChatModel
from langchain_core.tools import BaseTool, StructuredTool
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_openai import ChatOpenAI
from pydantic import HttpUrl, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from orgmap.dal.gateways.llm.context import token_counter
from orgmap.dal.gateways.llm.transport import InferenceTransport
from orgmap.dal.interfaces.llm import Admission
from orgmap.shared.agent_config.tools.helpers import MCP_DESCRIPTION
from orgmap.shared.errors import ConfigurationError
from orgmap.shared.llm_config import ModelSettings
from orgmap.shared.models.research import Input
from orgmap.shared.models.scope import RunScope

from .backend import backend


class MCPSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ORGMAP_MCP_", hide_input_in_errors=True)
    url: HttpUrl | None = None
    token: SecretStr | None = None
    organization_id: str | None = None
    env: str | None = None


class AgentClient:
    def __init__(self, settings: ModelSettings, mcp: MCPSettings, admission: Admission) -> None:
        self.admission = admission
        self.settings = settings
        self.mcp = mcp

    def context_policy(self) -> dict:
        return self.settings.context.model_dump()

    async def report_fits(self, report: str) -> bool:
        counter = token_counter(
            self.settings.require("researcher"), self.settings.context, self.settings.timeout_s
        )
        return await asyncio.to_thread(counter.text, report) <= self.settings.context.report

    def rates(self) -> tuple[float | None, float | None]:
        endpoint = self.settings.require("researcher")
        return endpoint.input_per_million, endpoint.output_per_million

    def chat(self) -> BaseChatModel:
        endpoint = self.settings.require("researcher")
        transport = InferenceTransport(self.settings, endpoint, self.admission)
        hints = self.settings.provider_hints
        return ChatOpenAI(
            model=endpoint.model,
            api_key=endpoint.api_key,
            base_url=endpoint.base_url,
            reasoning_effort="high"
            if (hints if hints is not None else not endpoint.gemma)
            else None,
            http_client=httpx.Client(transport=transport, timeout=self.settings.timeout_s),
            http_async_client=httpx.AsyncClient(
                transport=transport, timeout=self.settings.timeout_s
            ),
            disable_streaming=True,
            use_responses_api=False,
            timeout=self.settings.timeout_s,
            max_retries=0,
        )

    def backend(self, skills: dict[str, str]) -> BackendFactory:
        return backend(skills)

    async def tools(self, scope: RunScope) -> list[BaseTool]:
        cfg = self.mcp
        if cfg.url is None:
            return []
        if (cfg.organization_id, cfg.env) != (scope.organization_id, scope.env):
            return []
        if (
            cfg.url.scheme != "https"
            or cfg.url.username
            or cfg.url.password
            or cfg.url.query
            or not cfg.token
        ):
            raise ConfigurationError("The MCP summary service requires scoped HTTPS and a token")
        client = MultiServerMCPClient(
            {
                "research": {
                    "transport": "streamable_http",
                    "url": str(cfg.url),
                    "headers": {"Authorization": "Bearer " + cfg.token.get_secret_value()},
                }
            }
        )
        summaries = [tool for tool in await client.get_tools() if tool.name == "read_run_summary"]
        if len(summaries) != 1:
            raise ConfigurationError("Expected a read-only read_run_summary MCP tool")

        async def summary() -> str:
            result = await summaries[0].ainvoke(
                dict(organization_id=scope.organization_id, env=scope.env, run_id=str(scope.run_id))
            )
            return str(result)[:12000]

        return [
            StructuredTool.from_function(
                name="read_run_summary",
                coroutine=summary,
                args_schema=Input,
                description=MCP_DESCRIPTION,
            )
        ]
