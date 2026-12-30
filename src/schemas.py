"""Pydantic models for the RB-001 incident workflow."""

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class Schema(BaseModel):
    model_config = ConfigDict(
        extra="forbid", # No extra fields allowed
        str_strip_whitespace=True
    )


# Predefined reusable type of string with minimum length
NonEmptyText = Annotated[str, Field(min_length=1)]


class IncidentCategory(StrEnum):
    SERVICE_UNAVAILABLE = "service_unavailable"
    UNKNOWN = "unknown"


class ServiceStatus(StrEnum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    DOWN = "down"


class IncidentInput(Schema):
    description: NonEmptyText


class StructuredIncident(Schema):
    """The LLM must return every field, even when the service is unknown."""

    service: NonEmptyText | None
    category: IncidentCategory
    symptoms: list[NonEmptyText]
    missing_information: list[NonEmptyText]


class ServiceState(Schema):
    status: ServiceStatus
    latency_ms: Annotated[int, Field(strict=True, ge=0)] | None


class Preconditions(Schema):
    status: Literal["down"]


class VerificationRules(Schema):
    status: Literal["healthy"]
    latency_ms_below: int = Field(strict=True, gt=0)


class RunbookMetadata(Schema):
    """YAML front matter for the only supported runbook, RB-001."""

    id: Literal["RB-001"]
    category: Literal["service_unavailable"]
    allowed_actions: list[Literal["restart_service"]] = Field(min_length=1, max_length=1)
    preconditions: Preconditions
    verification: VerificationRules