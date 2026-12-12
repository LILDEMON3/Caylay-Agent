"""Tier: Cross-cutting · Describe a single organization without carrying database secrets."""

from typing import Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from orgmap.shared.constants import DEFAULT_PORT, MAX_PORT, MIN_PORT, OrganizationStatus


class OrganizationRegistration(BaseModel):
    """Require distinct logins so PostgreSQL can enforce environment isolation."""

    model_config = ConfigDict(
        frozen=True, extra="forbid", str_min_length=1, hide_input_in_errors=True
    )

    organization_id: str
    name: str
    db_host: str
    db_port: int = Field(default=DEFAULT_PORT, ge=MIN_PORT, le=MAX_PORT)
    db_name: str
    test_user: str
    prod_user: str

    @field_validator("organization_id", "name", "db_host", "db_name", "test_user", "prod_user")
    @classmethod
    def validate_name(cls, value: str) -> str:
        """Reject ambiguous names without silently rewriting organization IDs."""
        if value != value.strip():
            raise ValueError("Remove leading or trailing whitespace")
        return value

    @model_validator(mode="after")
    def validate_route(self) -> Self:
        """A single endpoint serves two independent logins."""
        if self.test_user == self.prod_user:
            raise ValueError("Test and prod require separate logins")
        if "," in self.db_host or "/" in self.db_host:
            raise ValueError("Specify one canonical database hostname or IP address")
        return self


class OrganizationRecord(OrganizationRegistration):
    """Only the registry assigns status, so registration cannot bypass activation."""

    status: OrganizationStatus
