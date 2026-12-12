"""Tier: Cross-cutting · Reject incompatible storage choices before opening resources."""

from typing import ClassVar

from orgmap.shared.config import StoreSettings
from orgmap.shared.constants import REQUIRED_CAPABILITIES, Capability
from orgmap.shared.errors import ConfigurationError
from orgmap.shared.registry import Registry


class StorageBackend:
    """Declare what an adapter can offer independently of connection credentials."""

    dialect: ClassVar[str]
    stores: ClassVar[frozenset[str]]
    capabilities: ClassVar[frozenset[Capability]]


def resolve_storage(
    settings: StoreSettings, registry: Registry[StorageBackend]
) -> dict[str, type[StorageBackend]]:
    """Validate the entire plan before a caller constructs its first repository."""
    plan = {}
    for store, name in settings.model_dump().items():
        try:
            backend = registry.resolve(name)
        except ConfigurationError as exc:
            raise ConfigurationError(f"Store {store!r}: {exc}") from exc

        missing = REQUIRED_CAPABILITIES.get(store, frozenset()) - backend.capabilities
        if missing:
            raise ConfigurationError(f"{store} requires {', '.join(sorted(missing))} from {name}")
        if store not in backend.stores:
            raise ConfigurationError(f"{name} does not provide the {store} store")
        plan[store] = backend
    return plan
