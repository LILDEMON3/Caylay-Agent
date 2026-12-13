"""Tier: Cross-cutting · Give callers stable exceptions independent of library errors."""


class ConfigurationError(Exception):
    """Report configuration failures without exposing the supplied values."""


class DatabaseRoutingError(Exception):
    """Refuse a transaction if the requested database or schema cannot be established."""


class MigrationBusyError(Exception):
    """Let an operator retry after another migration transaction releases the database."""


class LeaseLostError(Exception):
    """An expired or superseded worker cannot publish its results."""


class RunNotFoundError(Exception):
    """The requested run does not exist in the selected environment."""


class InvalidSubmission(Exception):
    """A run cannot start with the supplied sources and parameters."""


class JobConflictError(Exception):
    """A duplicate work key or active stage prevents a second schedule."""


class UnknownStageError(Exception):
    """The selected stage is unavailable in this deployment."""


class PauseRequested(Exception):
    """Leave a run resumable while a person reviews an interrupted action."""


class EvidenceUnavailable(Exception):
    """Working data has not been produced yet or has expired."""
