"""Tier: Cross-cutting · Load reviewed key digests without storing raw API credentials."""

import tomllib
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError

from orgmap.shared.constants import ApiDefaults
from orgmap.shared.errors import ConfigurationError
from orgmap.shared.models.scope import OrganizationScope


class Grant(OrganizationScope):
    digest: str = Field(pattern=ApiDefaults.DIGEST_PATTERN, repr=False)
    expires_at: AwareDatetime | None = None
    revoked: bool = False


class AccessPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)

    api_keys: tuple[Grant, ...]


class ApiKeys:
    """Bind each digest to exactly one organization and one environment."""

    def __init__(self, path: Path) -> None:
        try:
            with path.open("rb") as source:
                policy = AccessPolicy.model_validate(tomllib.load(source))
        except (OSError, ValueError, ValidationError):
            raise ConfigurationError("Cannot read or validate API key policy") from None
        self._keys = {key.digest: key for key in policy.api_keys}
        if len(self._keys) != len(policy.api_keys):
            raise ConfigurationError("API key digests must be unique")

    def authenticate(self, raw_key: str) -> Grant | None:
        digest = sha256(raw_key.encode()).hexdigest()
        key = self._keys.get(digest)
        if key is None or key.revoked:
            return None
        if key.expires_at is not None and key.expires_at <= datetime.now(UTC):
            return None
        return key
