"""Tier: BL · Phase 4 · Compile one pinned vocabulary into JSON Schema and local validation."""

import json
from string import Template
from typing import Any, Literal

from pydantic import create_model

from orgmap.bl.extraction.constants import ACTS, CATALOG_SECTIONS, CONTRACT, RELATIONS
from orgmap.shared.errors import ConfigurationError
from orgmap.shared.models.extraction import Catalog, CatalogOption, Claim, DialogueAct, Extraction


def default_catalog() -> Catalog:
    def options(items: dict[str, tuple[str, str]], kind: str) -> list[CatalogOption]:
        choices = {**items, "other": ("Other", f"Propose an unlisted {kind}")}
        return [
            CatalogOption(id=key, label=label, description=description, examples=[label])
            for key, (label, description) in choices.items()
        ]

    return Catalog(
        relation_to_unit=options(RELATIONS, "relation"),
        unit=options({}, "unit"),
        function=options({}, "function"),
        level=options({}, "level"),
        topic=options({}, "work topic"),
        dialogue_act=options(ACTS, "act including social conversation"),
    )


def output_model(catalog: Catalog) -> type[Extraction]:
    """A union ties each claim type to its own enum even inside a mixed section."""
    choices: dict[str, Any] = {}
    for kind, options in catalog.model_dump().items():
        ids = tuple(option["id"] for option in options)
        if "other" not in ids or len(set(ids)) != len(ids):
            raise ConfigurationError(f"{kind} needs unique IDs including other")
        choices[kind] = Literal[ids]

    def variant(kind: str) -> type[Claim]:
        return create_model(
            kind.title().replace("_", "") + "Claim",
            __base__=Claim,
            type=(Literal[kind], ...),  # type: ignore[arg-type]
            value=(choices[kind], ...),
        )

    act = choices["dialogue_act"]
    label = create_model("Act", __base__=DialogueAct, act=(act, ...), first_label=(act, ...))
    sections: dict[str, Any] = {
        "function_and_level": variant("function") | variant("level"),
        "relation_to_unit": variant("relation_to_unit") | variant("unit"),
        "work": variant("topic"),
        "dialogue_acts": label,
    }
    fields: dict[str, Any] = {name: (list[model], ...) for name, model in sections.items()}  # type: ignore[valid-type]
    return create_model(
        "ConversationExtraction",
        __base__=Extraction,
        **fields,
    )


def instructions(prompt: str, catalog: Catalog, output: type[Extraction]) -> str:
    contract = Template(CONTRACT).substitute(
        catalog=catalog.model_dump_json(), schema=json.dumps(output.model_json_schema())
    )
    return prompt + "\n\n" + contract


def validate_extraction(output: Extraction, tags: set[str]) -> None:
    """JSON Schema alone cannot express the one-label-per-input-segment rule."""
    labels = [act.msg_id for act in output.dialogue_acts]
    if len(labels) != len(tags) or set(labels) != tags:
        raise ValueError("Missing, duplicate, or foreign segment")
    for act in output.dialogue_acts:
        if act.act == "other" and not act.proposal:
            raise ValueError("Missing act proposal")
    for section in type(output).model_fields:
        if section == "dialogue_acts":
            continue
        for claim in getattr(output, section):
            if any(citation.msg_id not in tags for citation in claim.evidence):
                raise ValueError("Foreign citation")
            if section in CATALOG_SECTIONS and claim.value == "other" and not claim.proposal:
                raise ValueError("Missing catalog proposal")
