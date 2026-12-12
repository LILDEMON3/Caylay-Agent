"""Tier: Cross-cutting · Keep shared type aliases independent of runtime settings."""

from typing import Literal

type Environment = Literal["test", "prod"]
type LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR"]
