"""Tier: Composition root · Only load the optional spelling implementation when enabled."""

from collections.abc import Callable

from orgmap.bl.entities.service import Resolution
from orgmap.dal.interfaces.workspace import Workspace
from orgmap.dal.repositories.duckdb.entities.spelling import SplinkSpellings
from orgmap.dal.repositories.duckdb.entities.store import EntitySignals
from orgmap.shared.entity_config import EntitySettings
from orgmap.shared.models.scope import RunScope


def build_handler(workspace: Workspace) -> Callable[[RunScope, dict], None]:
    settings = EntitySettings()
    spellings = SplinkSpellings() if settings.splink_cleanup else None
    return Resolution(EntitySignals(workspace), settings, spellings).run
