"""Tier: BL · Build an immutable configuration from this run's pinned organization versions."""

import json
from dataclasses import dataclass
from hashlib import sha256

from orgmap.dal.interfaces.research import Versions
from orgmap.shared.agent_config.prompts.context import DEFAULT_SUMMARY
from orgmap.shared.agent_config.prompts.research import (
    CHART,
    CHART_RETRY,
    COORDINATE,
    INVESTIGATION_INSTRUCTIONS,
    LEAF_PROMPT,
    PROTOCOL,
    SPECS,
    SUMMARY_PROMPT,
)
from orgmap.shared.agent_config.prompts.review import PRIVACY, PROMPTS
from orgmap.shared.agent_config.roles import ORCHESTRATOR
from orgmap.shared.agent_config.skills.research import SKILLS
from orgmap.shared.agent_config.tools.helpers import INVESTIGATE
from orgmap.shared.agent_config.tools.permissions import (
    CHART_READS,
    CUSTOM_TOOLS,
    GRANTS,
    READ_TOOLS,
)
from orgmap.shared.errors import ConfigurationError
from orgmap.shared.inference_constants import SUMMARY_CHARS, SUMMARY_ROWS
from orgmap.shared.models.research import Investigations, Report
from orgmap.shared.models.results import ChartBatch
from orgmap.shared.models.scope import RunScope
from orgmap.shared.research_config import AgentPolicy

from ..verdicts import catalog


@dataclass(frozen=True)
class Configuration:
    policy: AgentPolicy
    skills: dict[str, str]
    prompts: dict[str, str]
    digest: str
    labels: dict[str, dict[str, str]]


def configure(
    scope: RunScope, versions: Versions, model: str, extras: list[str], context: dict
) -> Configuration:
    def pin(kind: str, name: str, default: str) -> str:
        content = versions.pinned(scope, kind, name)
        if content is None:
            versions.pin_default(scope, kind, name, default)
            return default
        return content

    default_policy = AgentPolicy()
    default_policy.allowlists = {name: sorted(grants) for name, grants in GRANTS.items()}
    policy = AgentPolicy.model_validate_json(
        pin("config", "research", default_policy.model_dump_json())
    )
    if set(policy.allowlists) != set(GRANTS) or policy.agent_seconds >= policy.lease_seconds:
        raise ConfigurationError(
            "Configure every role and keep the item deadline shorter than the lease"
        )
    for role, names in policy.allowlists.items():
        if set(names) - GRANTS[role]:
            raise ConfigurationError("Tool outside the reviewed role boundary")
    skills = {}
    for name, (desc, body) in SKILLS.items():
        text = f"---\nname: {name}\ndescription: {desc}\n---\n{body}"
        skills[name] = pin("skill", name, text)
    vocabulary = catalog(versions, scope)
    options = vocabulary.model_dump_json()
    labels = {
        "works_on" if field == "topic" else field: {
            o.id: o.label for o in getattr(vocabulary, field)
        }
        for field in type(vocabulary).model_fields
        if field != "dialogue_act"
    }
    skills["org-overlay"] += "\n" + options
    prompts = {
        name: pin("prompt", name, desc + " " + PROTOCOL) + PRIVACY + "\nCatalog: " + options
        for name, desc in SPECS.items()
    }
    prompts[ORCHESTRATOR] = pin("prompt", ORCHESTRATOR, COORDINATE) + PRIVACY
    prompts["chart"] = pin("prompt", "chart", CHART) + PRIVACY
    if policy.max_depth:
        for role in GRANTS:
            if INVESTIGATE not in policy.allowlists[role]:
                continue
            prompts[role] += "\n" + INVESTIGATION_INSTRUCTIONS
        prompts["investigator"] = pin("prompt", "investigator", LEAF_PROMPT) + PRIVACY
    reviews = {k: pin("prompt", k, v) for k, v in PROMPTS.items()}
    material = [
        policy.model_dump(),
        skills,
        prompts,
        reviews,
        model,
        extras,
        SPECS,
        context,
        SUMMARY_PROMPT,
        SUMMARY_ROWS,
        SUMMARY_CHARS,
        DEFAULT_SUMMARY,
        ChartBatch.model_json_schema(),
        CHART_RETRY,
        sorted(CHART_READS),
        Report.model_json_schema(),
        Investigations.model_json_schema(),
        INVESTIGATION_INSTRUCTIONS,
        sorted(CUSTOM_TOOLS),
        {k: sorted(v) for k, v in READ_TOOLS.items()},
    ]
    digest = sha256(json.dumps(material, sort_keys=True).encode()).hexdigest()
    return Configuration(policy, skills, prompts, digest, labels)
