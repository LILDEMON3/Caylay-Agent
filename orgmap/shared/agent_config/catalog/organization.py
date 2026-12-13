"""Tier: Shared · catalog · organization."""

from orgmap.shared.models.extraction import Catalog, CatalogOption

RELATIONS = {
    "core_member": ("Core member", "A central participant in the focal unit"),
    "member": ("Member", "A participant in the focal unit"),
    "same_function_other_unit": ("Same function in another unit", "A peer outside the focal unit"),
    "higher_echelon": ("Higher echelon", "A role above the focal unit"),
    "service_or_liaison": ("Service or liaison", "Provides support across unit boundaries"),
    "external_or_unknown": ("External or unknown", "Outside the unit or affiliation unclear"),
}
ACTS = {
    "command": ("Command or instruction", "Directs another party to act"),
    "request": ("Request", "Seeks assistance"),
    "approval": ("Approval", "Grants authorization"),
    "refusal": ("Refusal", "Declines a request"),
    "permission_request": ("Permission request", "Seeks authorization"),
    "report": ("Report or status update", "Communicates progress"),
    "question": ("Question", "Asks for information"),
    "answer": ("Answer", "Supplies requested information"),
    "acknowledgement": ("Acknowledgement", "Confirms receipt"),
    "escalation": ("Escalation", "Refers a matter to higher authority"),
    "assignment": ("Assignment", "Delegates responsibility"),
}
CATALOG_SECTIONS = ("function_and_level", "relation_to_unit", "work")
CLAIM_SECTIONS = ("identity", *CATALOG_SECTIONS, "hierarchy", "mentions")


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
