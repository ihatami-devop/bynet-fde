"""Classify a report without exposing live service health to the model."""

import os
from pathlib import Path
from dotenv import load_dotenv

from openai import OpenAI, OpenAIError

from schemas import IncidentInput, StructuredIncident
from tools import _load_services


PROMPT = Path(__file__).parent / "prompts/classifier.md"


def classify_incident(incident: IncidentInput) -> StructuredIncident:
    services = list(_load_services()["services"])
    instructions = PROMPT.read_text(encoding="utf-8")
    instructions += "\nService catalog: " + ", ".join(services)

    client = OpenAI(timeout=30, max_retries=0)
    response = client.responses.parse(
        model=os.getenv("OPENAI_MODEL"),
        instructions=instructions,
        input=incident.description,
        text_format=StructuredIncident,
        store=False,
    )

    result = response.output_parsed
    if response.status != "completed" or result is None:
        raise ValueError("The model did not return a complete classification.")
    if result.service is not None and result.service not in services:
        raise ValueError("The model selected a service outside the catalog.")
    return result