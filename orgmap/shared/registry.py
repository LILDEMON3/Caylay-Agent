"""Tier: Cross-cutting · Register provider classes without constructing clients at import time."""

from collections.abc import Callable

from orgmap.shared.errors import ConfigurationError


class Registry[T]:
    """Keep independent name spaces for storage, tracing and other provider families."""

    def __init__(self) -> None:
        self._providers: dict[str, type[T]] = {}

    def register(self, name: str) -> Callable[[type[T]], type[T]]:
        """Reject duplicate names so import order cannot silently change routing."""

        def decorate(provider: type[T]) -> type[T]:
            if not name.strip() or name in self._providers:
                raise ConfigurationError(f"Empty or duplicate provider name: {name!r}")
            self._providers[name] = provider
            return provider

        return decorate

    def resolve(self, name: str) -> type[T]:
        try:
            return self._providers[name]
        except KeyError:
            available = ", ".join(sorted(self._providers))
            raise ConfigurationError(f"Unknown provider {name!r}. Available: {available}") from None
