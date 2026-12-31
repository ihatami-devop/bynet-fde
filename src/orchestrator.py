"""Coordinate a new incident or resume a saved one."""

import argparse # For resuming
import os
from uuid import uuid4

from dotenv import load_dotenv
from openai import OpenAIError

from agent import investigate
from classifier import classify_incident
from persistence import load_state, record
from report import generate_report
from runbooks import retrieve_runbook
from schemas import IncidentInput, IncidentState, IncidentStatus, RunbookMetadata, ToolName
from tools import restart_service
from verification import verify_incident


def approve_and_restart(state: IncidentState, runbook: RunbookMetadata) -> None:
    action = state.proposed_action
    if state.status != IncidentStatus.PENDING_APPROVAL or not action:
        raise ValueError("No action is awaiting approval")
    if action.tool != ToolName.RESTART_SERVICE or action.tool not in runbook.allowed_actions:
        raise ValueError("Expected a permitted restart")

    print("Proposed action:", action.model_dump_json())
    record(state, "approval_requested", plan=action.model_dump())
    try:
        answer = input(f"Restart {action.arguments.service} in services.json? [y/N] ")
    except (EOFError, KeyboardInterrupt):
        answer = ""

    state.approved = answer.strip().lower() in {"y", "yes"}
    if not state.approved:
        state.status = IncidentStatus.REJECTED
        record(state, "rejected", approved=False)
        return

    # Save the operation ID before changing service state.
    state.operation_id = f"OP-{uuid4()}"
    state.status = IncidentStatus.EXECUTING
    record(state, "restart_requested", approved=True, operation_id=state.operation_id,
           service=action.arguments.service)
    try:
        restart_service(state, runbook)
    except (ValueError, OSError) as error:
        state.status = IncidentStatus.FAILED
        record(state, "restart_failed", error=str(error))
        raise

    state.status = IncidentStatus.VERIFYING
    record(state, "restart_recorded", operation_id=state.operation_id)
    verify_and_save(state, runbook)


def verify_and_save(state: IncidentState, runbook: RunbookMetadata) -> None:
    verify_incident(state, runbook)
    record(state, "verification", operation_id=state.operation_id,
           execution_verified=state.execution_verified, recovery_verified=state.recovery_verified,
           health=state.final_state.model_dump() if state.final_state else None)


def run_incident(state: IncidentState) -> None:
    """Continue from the last saved stage. Never repeat an interrupted write."""
    if state.status == IncidentStatus.RECEIVED and not state.structured_incident:
        report = IncidentInput(description=state.description)
        state.structured_incident = classify_incident(report)
        record(state, "classified", result=state.structured_incident.model_dump())

    incident = state.structured_incident
    if not incident or not incident.service or not incident.category or incident.missing_information:
        state.status = IncidentStatus.NEEDS_INFORMATION
        record(state, "needs_information", missing=incident.missing_information if incident else [])
        print("Please clarify the affected service and symptoms.")
        return

    print(incident.model_dump_json(indent=2))
    runbook, instructions = retrieve_runbook(incident.category)
    print("Selected runbook:", runbook.id)
    if state.runbook_id and state.runbook_id != runbook.id:
        raise ValueError("Saved runbook no longer matches the incident")

    if state.status in (IncidentStatus.RECEIVED, IncidentStatus.INVESTIGATING):
        state.runbook_id = runbook.id
        state.status = IncidentStatus.INVESTIGATING
        record(state, "runbook_selected", runbook_id=runbook.id)
        reason = investigate(state, runbook, instructions)
        record(state, "investigation_finished", reason=reason)
        print("Reason:", reason)

    if state.status == IncidentStatus.PENDING_APPROVAL:
        print("Observed health:", state.initial_state)
        approve_and_restart(state, runbook)
    elif state.status in (IncidentStatus.EXECUTING, IncidentStatus.VERIFYING):
        # The restart may have succeeded just before an interruption.
        state.status = IncidentStatus.VERIFYING
        verify_and_save(state, runbook)


def save_report(state: IncidentState) -> None:
    try:
        print("Report:", generate_report(state.incident_id))
    except (ValueError, OSError, KeyError, TypeError) as error:
        print("Could not generate report:", error)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--resume", metavar="INCIDENT_ID", help="Open a saved incident")
    args = parser.parse_args()
    load_dotenv()

    if args.resume:
        state = load_state(args.resume)
        if state.status not in (IncidentStatus.RECEIVED, IncidentStatus.INVESTIGATING,
                                IncidentStatus.PENDING_APPROVAL, IncidentStatus.EXECUTING,
                                IncidentStatus.VERIFYING):
            print(state.model_dump_json(indent=2))
            save_report(state)
            return
        record(state, "resumed")
    else:
        report = IncidentInput(description=input("Describe the incident: "))
        state = IncidentState(incident_id=f"INC-{uuid4()}", description=report.description)
        record(state, "received")

    print("Incident:", state.incident_id)
    try:
        if state.status in (IncidentStatus.RECEIVED, IncidentStatus.INVESTIGATING):
            if not os.getenv("OPENAI_API_KEY") or not os.getenv("OPENAI_MODEL"):
                raise ValueError("Set OPENAI_API_KEY and OPENAI_MODEL before running.")
        run_incident(state)
    except (OpenAIError, ValueError, OSError) as error:
        # Keep API credentials and raw provider responses out of the log.
        message = type(error).__name__ if isinstance(error, OpenAIError) else str(error)
        state.status = IncidentStatus.FAILED
        record(state, "error", message=message)
        save_report(state)
        raise SystemExit(message) from error

    if state.operation_id:
        print("Operation ID:", state.operation_id)
        print("Execution verified:", state.execution_verified)
        print("Final health:", state.final_state)
        print("Recovery verified:", state.recovery_verified)
    print("Final status:", state.status.value)
    save_report(state)


if __name__ == "__main__":
    main()