"""Classify a report and prepare the matching runbook for investigation."""

import os
from uuid import uuid4

from dotenv import load_dotenv
from openai import OpenAIError

from .classifier import classify_incident
from .runbooks import retrieve_runbook
from .schemas import IncidentInput, IncidentState, IncidentStatus


def prepare_incident(report: IncidentInput) -> tuple[IncidentState, str]:
    state = IncidentState(incident_id=f"INC-{uuid4()}", description=report.description)
    result = classify_incident(report)
    state.structured_incident = result

    if not result.service or not result.category or result.missing_information:
        state.status = IncidentStatus.NEEDS_INFORMATION
        return state, ""

    metadata, instructions = retrieve_runbook(result.category)
    state.runbook_id = metadata.id
    state.status = IncidentStatus.INVESTIGATING
    return state, instructions


if __name__ == "__main__":
    load_dotenv()
    if not os.getenv("OPENAI_API_KEY") or not os.getenv("OPENAI_MODEL"):
        raise SystemExit("Set OPENAI_API_KEY and OPENAI_MODEL before running.")

    try:
        report = IncidentInput(description=input("Describe the incident: "))
        state, instructions = prepare_incident(report)
        print("Incident:", state.incident_id)
        print(state.structured_incident.model_dump_json(indent=2))
        if state.status == IncidentStatus.NEEDS_INFORMATION:
            print("Please clarify the affected service and symptoms.")
        else:
            print("Selected runbook:", state.runbook_id)
            print(instructions)
    except OpenAIError as error:
        raise SystemExit(f"Classification failed: {type(error).__name__}") from error
    except (ValueError, OSError) as error:
        raise SystemExit(str(error)) from error
