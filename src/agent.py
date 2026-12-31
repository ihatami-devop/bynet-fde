"""Investigate one service and stop before any write."""

import json
import os
from pathlib import Path
from typing import Literal

from openai import OpenAI

import schemas
import tools
from persistence import record


PROMPT = Path(__file__).parent / "prompts/investigator.md"
MAX_READS = 4


class Decision(schemas.Schema):
    action: Literal["get_service_health", "restart_service", "clarify", "escalate"]
    reason: schemas.NonEmptyText


def read_health(state: schemas.IncidentState, service: str) -> schemas.ServiceState:
    """Retry a temporary read error once."""
    try:
        return tools.get_service_health(service)
    except OSError as error:
        record(state, "health_check_retry", service=service, error=type(error).__name__)
        return tools.get_service_health(service)


def ask_agent(client: OpenAI, prompt: str, context: dict) -> Decision:
    """Ask the model for one next step."""
    response = client.responses.parse(
        model=os.getenv("OPENAI_MODEL"),
        instructions=prompt,
        input=json.dumps(context, ensure_ascii=False),
        text_format=Decision,
        store=False,
    )
    if response.status != "completed" or response.output_parsed is None:
        return Decision(action="escalate", reason="The model did not return a complete decision.")
    return response.output_parsed


def propose_restart(state: schemas.IncidentState, runbook: schemas.RunbookMetadata, reason: str) -> str:
    """Check the latest reading and prepare a proposal for human approval."""
    health = state.initial_state
    allowed = "restart_service" in runbook.allowed_actions
    if not allowed or health is None or health.status != runbook.preconditions.status:
        state.status = schemas.IncidentStatus.ESCALATED
        return "The runbook and observed health do not support a restart."

    state.proposed_action = schemas.ToolCall(
        tool="restart_service",
        arguments=schemas.ToolArguments(service=state.structured_incident.service),
        reason=reason,
    )
    state.status = schemas.IncidentStatus.PENDING_APPROVAL
    return reason


def investigate(state: schemas.IncidentState, runbook: schemas.RunbookMetadata, instructions: str) -> str:
    """Keep asking for the next step until the agent stops requesting health checks."""
    incident = state.structured_incident
    if state.status != schemas.IncidentStatus.INVESTIGATING or not incident or not incident.service:
        raise ValueError("Expected an incident ready for investigation")
    if runbook.id != state.runbook_id or runbook.category != incident.category:
        raise ValueError("Runbook does not match the incident")

    state.approved = None
    state.proposed_action = None
    state.initial_state = None
    observations = []
    context = {
        "incident": incident.model_dump(),
        "rules": runbook.model_dump(),
        "runbook": instructions,
        "observations": observations,
    }
    client = OpenAI(timeout=30, max_retries=0)
    prompt = PROMPT.read_text(encoding="utf-8")

    while True:
        decision = ask_agent(client, prompt, context)
        record(state, "agent_decision", **decision.model_dump())

        if decision.action == "clarify":
            state.status = schemas.IncidentStatus.NEEDS_INFORMATION
            return decision.reason

        if decision.action == "escalate":
            state.status = schemas.IncidentStatus.ESCALATED
            return decision.reason

        if decision.action == "restart_service":
            return propose_restart(state, runbook, decision.reason)

        # Only a health check continues the loop.
        if len(observations) >= MAX_READS:
            state.status = schemas.IncidentStatus.ESCALATED
            return "Health check limit reached."

        try:
            state.initial_state = read_health(state, incident.service)
        except (OSError, ValueError) as error:
            state.status = schemas.IncidentStatus.FAILED
            return f"Health check failed: {error}"

        observations.append(state.initial_state.model_dump())
        record(state, "get_service_health", service=incident.service, result=observations[-1])