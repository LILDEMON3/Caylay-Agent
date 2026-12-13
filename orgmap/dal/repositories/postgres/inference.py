"""Tier: DAL · Share one inference ceiling across organizations and deployment legs."""

from collections.abc import Iterator
from contextlib import contextmanager
from random import uniform
from time import monotonic, sleep

import psycopg

from orgmap.dal.interfaces.llm import ModelFailure
from orgmap.shared import inference_constants as limits
from orgmap.shared.config import Settings
from orgmap.shared.sql.constants import POSTGRES

SLOT = psycopg.sql.SQL((POSTGRES / "inference" / "inference_slot.sql").read_text())


class RegistryAdmission:
    def __init__(self, settings: Settings, slots: int) -> None:
        self.settings, self.slots = settings, slots

    @contextmanager
    def acquire(self, timeout: float) -> Iterator[None]:
        settings = self.settings
        deadline = monotonic() + timeout
        # A pooled session could keep a slot forever. Close this dedicated session on every exit.
        with psycopg.connect(
            host=settings.registry_host,
            port=settings.registry_port,
            dbname=settings.registry_database,
            user=settings.registry_user,
            password=settings.registry_password.get_secret_value()
            if settings.registry_password
            else None,
            connect_timeout=settings.connect_timeout_s,
            autocommit=True,
        ) as conn:
            while monotonic() < deadline:
                if conn.execute(SLOT, (self.slots, limits.SLOT_NAMESPACE)).fetchone():
                    yield
                    return
                sleep(uniform(limits.POLL_SECONDS / 2, limits.POLL_SECONDS))
            raise ModelFailure("Timed out waiting for an inference slot")
