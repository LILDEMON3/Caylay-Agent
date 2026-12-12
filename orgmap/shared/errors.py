"""Tier: Cross-cutting · Give callers stable exceptions independent of library errors."""


class ConfigurationError(Exception):
    """Report configuration failures without exposing the supplied values."""


class DatabaseRoutingError(Exception):
    """Refuse a transaction if the requested database or schema cannot be established."""


class MigrationBusyError(Exception):
    """Let an operator retry after another migration transaction releases the database."""
