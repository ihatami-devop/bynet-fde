from pathlib import Path

import yaml

from .schemas import IncidentCategory, RunbookMetadata


RUNBOOK_DIR = Path(__file__).resolve().parents[1] / "data/runbooks"
RUNBOOKS = {
    IncidentCategory.SERVICE_UNAVAILABLE: "RB-001",
    IncidentCategory.HIGH_LATENCY: "RB-002",
    IncidentCategory.DEPENDENCY_FAILURE: "RB-003",
}

def load_runbook(path: Path) -> tuple[RunbookMetadata, str]:
    """Separate the YAML rules from the Markdown instructions."""
    text = path.read_text(encoding="utf-8")
    header, separator, instructions = text.partition("\n---\n")
    if not header.startswith("---\n") or not separator or not instructions.strip():
        raise ValueError(f"{path.name} needs YAML front matter and instructions")

    try:
        rules = yaml.safe_load(header.removeprefix("---\n"))
    except yaml.YAMLError as error:
        raise ValueError(f"Invalid YAML in {path.name}") from error

    return RunbookMetadata.model_validate(rules), instructions.strip()


def retrieve_runbook(category: IncidentCategory | None) -> tuple[RunbookMetadata, str]:
    """Select a local runbook using the incident's validated category."""
    runbook_id = RUNBOOKS.get(category)
    if not runbook_id:
        raise ValueError(f"No runbook configured for category: {category}")

    metadata, instructions = load_runbook(RUNBOOK_DIR / f"{runbook_id}.md")
    if metadata.id != runbook_id or metadata.category != category:
        raise ValueError(f"{runbook_id} metadata does not match the category mapping")

    return metadata, instructions
