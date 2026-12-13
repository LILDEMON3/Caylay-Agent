"""Tier: BL · Phase 6 · Group compatible references without assigning identities."""

import json
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from uuid import uuid5

import structlog
from rapidfuzz import fuzz

from orgmap.dal.interfaces.entities import Signals, Spellings
from orgmap.shared.entity_config import EntitySettings
from orgmap.shared.models.entities import Grouping, Mention
from orgmap.shared.models.scope import RunScope


def _normalized(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def _hints(mention: Mention) -> dict[str, str]:
    return {
        key: _normalized(value)
        for key, value in mention.model_dump(exclude_none=True).items()
        if key.endswith("_hint") and value.strip()
    }


@dataclass
class Profile:
    cluster_id: str
    hints: dict[str, str]

    def accepts(self, hints: dict[str, str]) -> bool:
        return all(self.hints.get(key, value) == value for key, value in hints.items())


class Resolution:
    def __init__(
        self, store: Signals, settings: EntitySettings, spellings: Spellings | None
    ) -> None:
        self.store = store
        self.settings = settings
        self.spellings = spellings

    def _spellings(self, keys: set[str]) -> dict[str, str]:
        if self.spellings is None or len(keys) < 2:
            return {}
        aliases: dict[str, str] = {}
        for left, right in sorted(self.spellings.pairs(keys)):
            first, second = sorted((left, right))
            canonical = aliases.get(first, first)
            if (
                second not in aliases
                and fuzz.ratio(canonical, second) >= 100 * self.settings.spelling_similarity
            ):
                aliases[second] = canonical
        return aliases

    def groups(self, scope: RunScope, mentions: list[Mention]) -> list[Grouping]:
        aliases = self._spellings({_normalized(m.surface_text) for m in mentions})
        profiles: dict[str, list[Profile]] = defaultdict(list)
        groups = []
        # Specific references first. A bare name must never bridge conflicting profiles.
        ordered = sorted(mentions, key=lambda m: (-len(_hints(m)), m.mention_id))
        for mention in ordered:
            hints = _hints(mention)
            key = _normalized(mention.surface_text)
            name = aliases.get(key, key)
            compatible = [p for p in profiles[name] if p.accepts(hints)]
            if len(compatible) == 1:
                profile = compatible[0]
                profile.hints.update(hints)
            else:
                identity = json.dumps([name, hints], sort_keys=True)
                profile = Profile(str(uuid5(scope.run_id, identity)), hints)
                if profile not in profiles[name]:
                    profiles[name].append(profile)
            groups.append(
                Grouping(
                    mention_id=mention.mention_id,
                    cluster_id=profile.cluster_id,
                    surface_key=key,
                    cluster_key=name,
                )
            )
        return groups

    def run(self, scope: RunScope, payload: dict) -> None:
        mentions = self.store.mentions(scope)
        self.store.publish(scope, self.groups(scope, mentions), self.settings)
        structlog.get_logger().info("mention_candidates_published", outcome="success")
