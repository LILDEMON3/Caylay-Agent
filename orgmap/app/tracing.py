"""Tier: Composition root · Share one exporter and context stack per configuration."""

from functools import cache

from orgmap.dal.gateways.opik.exporter import exporters
from orgmap.shared.config import Settings
from orgmap.shared.tracing import Tracer, TraceSettings


@cache
def _tracer(settings: TraceSettings) -> Tracer:
    return exporters.resolve(settings.provider)(settings)


def get_tracer(settings: Settings) -> Tracer:
    return _tracer(settings.tracing)
