import json
from pathlib import Path

if __package__:
    from .schemas import IncidentState, RunbookMetadata, ServiceState, ToolArguments, ToolName
else:
    from schemas import IncidentState, RunbookMetadata, ServiceState, ToolArguments, ToolName


SERVICES_FILE = Path(__file__).resolve().parents[1] / "data/services/services.json"


def _load_services() -> dict:
    with open(SERVICES_FILE, encoding="utf-8") as file:
        services = json.load(file)

    if not isinstance(services, dict) or not isinstance(services.get("services"), dict):
        raise ValueError("Expected a 'services' object in services.json")
    return services


def _service_state(services: dict, service: str) -> ServiceState:
    if service not in services["services"]:
        raise ValueError(f"Unknown service: {service}")
    return ServiceState.model_validate(services["services"][service])


def get_service_health(service: str) -> ServiceState:
    """Read the latest health of one service without changing its state."""
    service = ToolArguments(service=service).service
    return _service_state(_load_services(), service)


def restart_service(incident: IncidentState, runbook: RunbookMetadata) -> str:
    """Apply an approved restart once and return its operation ID."""
    action = incident.proposed_action
    if incident.approved is not True:
        raise PermissionError("Restart requires explicit approval")
    if not action or action.tool != ToolName.RESTART_SERVICE:
        raise ValueError("Expected a restart plan")
    if incident.runbook_id != runbook.id:
        raise ValueError("Runbook does not match the incident")
    if action.tool not in runbook.allowed_actions:
        raise PermissionError("Runbook does not allow restarts")
    if not incident.operation_id or not incident.operation_id.strip():
        raise ValueError("Missing operation ID")

    service = action.arguments.service
    if not incident.structured_incident or incident.structured_incident.service != service:
        raise ValueError("Restart target does not match the incident")
    if incident.structured_incident.category != runbook.category:
        raise ValueError("Runbook category does not match the incident")

    services = _load_services()
    operations = services.get("completed_operations")
    if not isinstance(operations, list):
        raise ValueError("Expected a completed_operations list")

    record = {
        "operation_id": incident.operation_id,
        "incident_id": incident.incident_id,
        "service": service,
        "action": action.tool.value,
    }
    for previous in operations:
        if previous["operation_id"] == incident.operation_id:
            if previous != record:
                raise ValueError("Operation ID already used for a different request")
            return incident.operation_id

    current = _service_state(services, service)
    if current != incident.initial_state:
        raise ValueError("Service state changed since approval")
    if current.status != runbook.preconditions.status:
        raise ValueError("Service status does not meet the runbook precondition")

    # Commit the simulated recovery and its receipt together.
    services["services"][service] = {"status": "healthy", "latency_ms": 120}
    operations.append(record)
    temporary = SERVICES_FILE.with_suffix(".tmp")
    temporary.write_text(json.dumps(services, indent=2) + "\n", encoding="utf-8")
    temporary.replace(SERVICES_FILE)
    return incident.operation_id


if __name__ == "__main__":
    print(get_service_health("api-gateway"))