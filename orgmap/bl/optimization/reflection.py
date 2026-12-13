"""Tier: BL · Require an independent purpose check before trialing a proposed revision."""

import json
from collections.abc import Mapping, Sequence
from hashlib import sha256
from typing import Any

from orgmap.bl.optimization.constants import FRONT_MATTER_END
from orgmap.dal.interfaces.llm import LLMClient
from orgmap.shared.agent_config.prompts.optimization import CHECK, REFLECT
from orgmap.shared.models.feedback import Version
from orgmap.shared.models.optimization import Proposal, PurposeCheck
from orgmap.shared.models.scope import RunScope


class Reflect:
    """GEPA's public instruction proposer hook keeps all provider attempts on our gateway."""

    def __init__(
        self, scope: RunScope, source: Version, client: LLMClient, byte_limit: int
    ) -> None:
        self.scope = scope
        self.source = source
        self.client = client
        self.byte_limit = byte_limit
        self.proposals: list[str] = []

    def __call__(
        self,
        candidate: dict[str, str],
        reflective_dataset: Mapping[str, Sequence[Mapping[str, Any]]],
        components_to_update: list[str],
    ) -> dict[str, str]:
        changes = {}
        for key in components_to_update:
            old = candidate[key]
            content = json.dumps(
                {
                    "purpose": self.source.purpose,
                    "component": old,
                    "reviews": [row.get("Feedback") for row in reflective_dataset[key]],
                }
            )
            proposal = self.client.complete(
                self.scope,
                role="researcher",
                purpose="gepa_reflection",
                prompt_version=sha256(REFLECT.encode()).hexdigest(),
                system=REFLECT,
                content=content,
                output=Proposal,
            )
            if proposal.body != old and self.permitted(proposal.body):
                changes[key] = proposal.body
                self.proposals.append(proposal.body)
            else:
                changes[key] = old
        return changes

    def permitted(self, body: str) -> bool:
        if len(body.encode()) > self.byte_limit:
            return False
        if self.source.kind == "skill":
            header, separator, _ = self.source.body.partition(FRONT_MATTER_END)
            if not separator or not body.startswith(header + separator):
                return False
        result = self.client.complete(
            self.scope,
            role="checker",
            purpose="gepa_scope_check",
            prompt_version=sha256(CHECK.encode()).hexdigest(),
            system=CHECK,
            content=json.dumps(
                {"purpose": self.source.purpose, "original": self.source.body, "proposal": body}
            ),
            output=PurposeCheck,
        )
        return result.preserved
