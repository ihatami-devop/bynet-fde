"""Pydantic models for incident handling and runbook configuration."""

from enum import StrEnum
from typing import Annotated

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
    HIGH_LATENCY = "high_latency"
    DEPENDENCY_FAILURE = "dependency_failure"
    NO_FAULT_DETECTED = "no_fault_detected"


class ActionName(StrEnum):
    RESTART_SERVICE = "restart_service"
    SCALE_SERVICE = "scale_service"
    ROLLBACK_DEPLOYMENT = "rollback_deployment"


class ServiceStatus(StrEnum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    DOWN = "down"


class IncidentInput(Schema):
    description: NonEmptyText


class StructuredIncident(Schema):
    """The LLM must return every field, even when the service is unknown."""

    service: NonEmptyText | None
    category: IncidentCategory | None
    symptoms: list[NonEmptyText]
    missing_information: list[NonEmptyText]


class ServiceState(Schema):
    status: ServiceStatus
    # Accept nonnegative integers or None. Reject numeric strings.
    latency_ms: Annotated[int, Field(strict=True, ge=0)] | None


class Preconditions(Schema):
    status: ServiceStatus


class VerificationRules(Schema):
    status: ServiceStatus
    latency_ms_below: int = Field(strict=True, gt=0)


class RunbookMetadata(Schema):
    """Shared YAML front matter for incident runbooks."""

    id: str = Field(pattern=r"^RB-[0-9]{3}$")
    category: IncidentCategory
    allowed_actions: list[ActionName]  # Empty for runbooks that only escalate.
    preconditions: Preconditions
    verification: VerificationRules


class ToolName(StrEnum):
    GET_SERVICE_HEALTH = "get_service_health"
    RESTART_SERVICE = ActionName.RESTART_SERVICE


class ToolArguments(Schema):
    service: NonEmptyText


class ToolCall(Schema):
    """A tool request from the agent. Python handles approval and execution."""

    tool: ToolName
    arguments: ToolArguments
    reason: NonEmptyText


class IncidentStatus(StrEnum):
    RECEIVED = "received"
    INVESTIGATING = "investigating"
    NEEDS_INFORMATION = "needs_information"
    PENDING_APPROVAL = "pending_approval"
    REJECTED = "rejected"
    EXECUTING = "executing"
    VERIFYING = "verifying"
    RESOLVED = "resolved"
    UNRESOLVED = "unresolved"
    FAILED = "failed"
    ESCALATED = "escalated"


class IncidentState(Schema):
    """Workflow snapshot. Fields are filled in as the incident progresses."""

    incident_id: NonEmptyText
    description: NonEmptyText
    status: IncidentStatus = IncidentStatus.RECEIVED

    structured_incident: StructuredIncident | None = None
    runbook_id: str | None = Field(default=None, pattern=r"^RB-[0-9]{3}$")
    initial_state: ServiceState | None = None

    proposed_action: ToolCall | None = None
    approved: bool | None = Field(default=None, strict=True)
    operation_id: NonEmptyText | None = None

    final_state: ServiceState | None = None
    execution_verified: bool | None = Field(default=None, strict=True)
    recovery_verified: bool | None = Field(default=None, strict=True)