"""Tier: Shared · Resolve packaged SQL independently of the working directory."""

from pathlib import Path

ROOT = Path(__file__).parent
POSTGRES = ROOT / "postgres"
DUCKDB = ROOT / "duckdb"
MIGRATIONS = POSTGRES / "migrations"
