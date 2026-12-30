# IT Incident Resolution Assistant

The assistant helps an operator investigate an incident, approve a proposed fix and confirm that the service recovered. It runs from the command line and uses [local JSON data](../data/services/services.json) to simulate an application environment.

**The AI chooses what to investigate and recommends an action. Python enforces the rules, requests human approval and verifies the outcome.**

[View the workflow diagram](workflow.svg)

## Incident workflow

An operator reports “The inventory service is down.”

1. **Intake.** Python validates the description, assigns an incident ID and saves the request. Submitting an existing ID resumes the incident or returns its recorded outcome.
2. **Classification.** The OpenAI classifier extracts the affected service, category, symptoms and missing details from an English or Hebrew report. Pydantic validates the response. If the target or symptoms are unclear, the CLI asks for clarification.
3. **Runbook retrieval.** Python maps the category to a local runbook and checks its ID and category. The agent receives the Markdown instructions. Python uses the validated YAML rules to decide which actions are permitted.
4. **Investigation.** The agent requests `get_service_health` for `inventory-service`. Python validates the request, runs the tool and returns the observation. The agent can request another check, ask for clarification, escalate or propose a fix. If four reads leave insufficient evidence, Python escalates.
5. **Approval.** For a confirmed outage, the agent proposes `restart_service`. Python checks the target, allowed actions and preconditions. It shows the operator the evidence, runbook ID and exact proposed change. Only an explicit yes permits execution.
6. **Execution.** Python rechecks the approved plan and service state. Any change requires reassessment and fresh approval. The simulator writes the new service state and operation ID together. Replaying the same operation returns its recorded ID without restarting again.
7. **Verification.** Python confirms that the approved operation was recorded exactly once for the correct service and action. It then reads the service again. For RB-001, recovery requires `healthy` status and measured latency below 1,000 ms. Both checks must pass to resolve the incident.

## Runbook coverage

| Runbook | Reported problem | Response |
|---|---|---|
| [RB-001](../data/runbooks/RB-001.md) | Service unavailable | Propose a restart only when health confirms the service is down. |
| RB-002 | High latency | Check measured latency against the runbook threshold before proposing a restart. |
| RB-003 | Dependency failure | Check the affected dependency and escalate if it is unhealthy. |
| RB-004 | Reported issue with healthy readings | Ask for reproduction steps and timing. |

## Failure handling and records

Python validates tool inputs and outputs, retries a temporary read failure once and stops on invalid data. If a restart succeeds but recovery cannot be confirmed, the incident stays unresolved and is escalated.

- `state.json` stores progress, observations, the proposed action, approval and verification results.
- `audit.jsonl` records timestamped decisions, tool calls, errors and outcomes under the incident ID.
- `report.html` summarizes the evidence, action and final status for the operator.

## Interfaces and testing

The CLI supports the full workflow. An optional web UI can show the incident timeline and approval prompt. An n8n integration can deliver approval requests and notifications. Python validates each response against the pending incident and action.

Automated tests cover missing input, runbook selection, rejected or stale approvals, tool failures, duplicate requests and failed recovery. A live demo uses the OpenAI API. The HTML As-Built handover documents the delivered workflow, test results, limitations and any differences from this design.
