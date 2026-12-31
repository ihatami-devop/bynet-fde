"""Verify the saved operation and independently check service recovery."""

import tools
from schemas import IncidentState, IncidentStatus, RunbookMetadata


def verify_execution(state: IncidentState) -> bool:
    action = state.proposed_action
    if not state.operation_id or not action:
        return False

    operations = tools._load_services().get("completed_operations")
    if not isinstance(operations, list):
        return False

    matches = []
    for record in operations:
        if not isinstance(record, dict):
            return False
        if record.get("operation_id") == state.operation_id:
            matches.append(record)

    if len(matches) != 1:
        return False

    record = matches[0]
    return (
        record.get("incident_id") == state.incident_id
        and record.get("service") == action.arguments.service
        and record.get("action") == action.tool.value
    )


def verify_recovery(state: IncidentState, runbook: RunbookMetadata) -> bool:
    health = tools.get_service_health(state.proposed_action.arguments.service)
    state.final_state = health
    rules = runbook.verification
    return (
        health.status == rules.status
        and health.latency_ms is not None
        and health.latency_ms < rules.latency_ms_below
    )


def verify_incident(state: IncidentState, runbook: RunbookMetadata) -> None:
    if state.status != IncidentStatus.VERIFYING or state.approved is not True:
        raise ValueError("Expected an approved incident awaiting verification")

    state.final_state = None
    state.recovery_verified = None
    state.execution_verified = None
    try:
        if state.runbook_id != runbook.id:
            raise ValueError("Runbook does not match the incident")
        state.execution_verified = verify_execution(state)
        if not state.execution_verified:
            state.status = IncidentStatus.FAILED
            return

        state.recovery_verified = verify_recovery(state, runbook)
    except (OSError, ValueError):
        state.status = IncidentStatus.FAILED
        raise

    state.status = IncidentStatus.RESOLVED if state.recovery_verified else IncidentStatus.UNRESOLVED
