"""Tier: DAL · Keep migration paths independent of the operator's working directory."""

from pathlib import Path
from types import MappingProxyType
from typing import Final

from orgmap.shared.constants import PROD_SCHEMA, REGISTRY_SCHEMA, TEST_SCHEMA
from orgmap.shared.sql.constants import MIGRATIONS

ROOT: Final = Path(__file__).parent
HISTORIES: Final = MappingProxyType(
    {
        REGISTRY_SCHEMA: ROOT / "registry",
        TEST_SCHEMA: ROOT / "organization",
        PROD_SCHEMA: ROOT / "organization",
    }
)
CHECK_TARGET: Final = MIGRATIONS / "checks" / "check_target.sql"
LOCK_SQL: Final = MIGRATIONS / "checks" / "lock.sql"
# ASCII ORGMAP encoded as a positive PostgreSQL bigint.
LOCK_KEY: Final = int.from_bytes(b"ORGMAP", "big")
HEAD: Final = "head"
BASE: Final = "base"
CHECK_RUNTIME_ACCESS: Final = MIGRATIONS / "checks" / "check_runtime_access.sql"
OTHER_SCHEMA: Final = MappingProxyType({TEST_SCHEMA: PROD_SCHEMA, PROD_SCHEMA: TEST_SCHEMA})
