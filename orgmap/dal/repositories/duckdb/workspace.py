"""Tier: DAL · Serialize DuckDB access on volumes with cross-host POSIX locking."""

import fcntl
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from hashlib import sha256
from pathlib import Path
from time import monotonic, sleep

import duckdb

from orgmap.dal.repositories.duckdb import constants
from orgmap.shared.config import Settings
from orgmap.shared.models.scope import RunScope


class VolumeWorkspace:
    """Use a dedicated database per run so unrelated organizations can progress concurrently."""

    def __init__(
        self, settings: Settings, commit_guard: Callable[[RunScope], AbstractContextManager[None]]
    ) -> None:
        self._settings = settings
        self._commit_guard = commit_guard

    @contextmanager
    def exclusive(self, scope: RunScope) -> Iterator[Path]:
        """Keep lock files outside removable data directories so waiters share one inode."""
        tenant = sha256(scope.organization_id.encode()).hexdigest()
        root = self._settings.workspace_root / tenant / scope.env
        root.mkdir(parents=True, exist_ok=True)
        directory = root / scope.run_id.hex
        deadline = monotonic() + self._settings.workspace_lock_wait_s
        with directory.with_suffix(constants.LOCK_SUFFIX).open("a") as handle:
            while True:
                try:
                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if monotonic() >= deadline:
                        raise TimeoutError("Run workspace is busy") from None
                    sleep(constants.LOCK_POLL_S)
            yield directory

    @contextmanager
    def connect(
        self, scope: RunScope, *, read_only: bool = False
    ) -> Iterator[duckdb.DuckDBPyConnection]:
        """Close on every exit for failover. Uncommitted changes roll back on close."""
        config: dict[str, str | bool | int | float | list[str]] = {
            "threads": str(self._settings.workspace_threads),
            "memory_limit": f"{self._settings.workspace_memory_mb}MB",
            "enable_external_access": "false",
        }
        with self.exclusive(scope) as directory:
            # Browsing evidence after cleanup must not recreate a run directory.
            if not read_only:
                directory.mkdir(exist_ok=True)
            connection = duckdb.connect(
                str(directory / constants.DATABASE_FILE), config=config, read_only=read_only
            )
            try:
                connection.begin()
                yield connection
                with self._commit_guard(scope):
                    connection.commit()
            finally:
                connection.close()
