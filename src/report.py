"""Build a standalone HTML report from a saved incident."""

import json
from html import escape # Similar to Jinja2
from pathlib import Path

from persistence import incident_folder, load_state


def health_text(health):
    if health is None:
        return "Not checked"
    latency = "no reading" if health.latency_ms is None else f"{health.latency_ms} ms"
    return f"{health.status} · {latency}"


def generate_report(incident_id: str) -> Path:
    state = load_state(incident_id)
    folder = incident_folder(incident_id)
    incident = state.structured_incident
    checks = {True: "Passed", False: "Failed", None: "Not checked"}
    approval = {True: "Approved", False: "Rejected", None: "Not recorded"}

    summary = {
        "Service": incident.service if incident else None,
        "Category": incident.category if incident else None,
        "Runbook": state.runbook_id,
        "Proposed action": state.proposed_action.tool if state.proposed_action else None,
        "Human approval": approval[state.approved],
        "Operation ID": state.operation_id,
        "Before": health_text(state.initial_state),
        "After": health_text(state.final_state),
        "Execution check": checks[state.execution_verified],
        "Recovery check": checks[state.recovery_verified],
    }
    rows = ""
    for label, value in summary.items():
        rows += f"<tr><th>{label}</th><td>{escape(value or '—')}</td></tr>"

    timeline = ""
    with (folder / "audit.jsonl").open(encoding="utf-8") as log:
        for line in log:
            event = json.loads(line)
            if event["incident_id"] != incident_id:
                raise ValueError("Audit entry belongs to another incident")
            details = json.dumps(event["details"], ensure_ascii=False, indent=2)
            timeline += f"""
            <li><strong>{escape(event['event'].replace('_', ' '))}</strong>
                · {escape(event['status'])}<br>
                <small>{escape(event['timestamp'])}</small>
                <pre>{escape(details)}</pre></li>"""

    html = f"""<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Incident {incident_id}</title>
<style>
body {{ max-width: 760px; margin: 3rem auto; padding: 0 1rem; color: #17324a;
       font: 16px/1.5 system-ui; overflow-wrap: anywhere }}
h1 {{ border-top: 5px solid #167268; padding-top: 1rem }}
table {{ width: 100%; border-collapse: collapse; text-align: left }}
th, td {{ padding: .5rem; border-bottom: 1px solid #dae3e7 }}
small {{ color: #526574 }}
pre {{ background: #f1f5f7; padding: .75rem; white-space: pre-wrap }}
li {{ break-inside: avoid }}
</style>
<h1>Incident report · {state.status.replace('_', ' ').title()}</h1>
<small>{incident_id}</small>
<p dir="auto">Incident description: "{escape(state.description)}"</p>
<table>{rows}</table>
<h2>Audit trail</h2>
<ol>{timeline}</ol>
</html>"""
    path = folder / "report.html"
    path.write_text(html, encoding="utf-8")
    return path
