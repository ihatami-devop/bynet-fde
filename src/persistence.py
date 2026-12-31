"""One current snapshot and one chronological event log per incident."""

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from schemas import IncidentState

INCIDENTS_DIR = Path(__file__).resolve().parents[1] / "data/incidents"


def incident_folder(incident_id: str) -> Path:
    if not re.fullmatch(r"INC-[a-zA-Z0-9-]+", incident_id):
        raise ValueError("Invalid incident ID")
    return INCIDENTS_DIR / incident_id


def load_state(incident_id: str) -> IncidentState:
    path = incident_folder(incident_id) / "state.json"
    state = IncidentState.model_validate_json(path.read_text(encoding="utf-8"))
    if state.incident_id != incident_id:
        raise ValueError("Saved incident ID does not match the folder")
    return state


def record(state: IncidentState, event: str, **details) -> None:
    folder = incident_folder(state.incident_id)
    folder.mkdir(parents=True, exist_ok=True)

    # Replace the snapshot only after the entire file has been written.
    temp = folder / "state.tmp"
    temp.write_text(state.model_dump_json(indent=2), encoding="utf-8")
    temp.replace(folder / "state.json")

    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "incident_id": state.incident_id,
        "status": state.status,
        "event": event,
        "details": details,
    }
    with (folder / "audit.jsonl").open("a", encoding="utf-8") as log:
        log.write(json.dumps(entry, ensure_ascii=False) + "\n")