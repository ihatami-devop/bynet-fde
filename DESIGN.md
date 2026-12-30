# IT Incident Resolution Assistant

The AI classifies incidents and proposes tools. **Python controls approval, execution, verification and reporting.** The CLI simulates service changes in JSON.

![Incident workflow](docs/workflow.svg)

## Example workflow

An operator reports “The inventory service is completely down.”

1. **Intake.** Python validates the request and assigns an ID before calling the model. A repeated ID resumes the saved request or returns its result.
2. **Classify.** The LLM extracts the service, symptoms, category and missing details. Python validates the output and asks for clarification if needed.
3. **Retrieve.** Python maps the category to a local runbook, validates its YAML and supplies the runbook to the agent. For example, `service_unavailable` selects [RB-001](data/runbooks/RB-001.md). Unknown categories require clarification or escalation.
4. **Investigate.** The agent chooses a tool. Python validates its arguments and checks the tool registry. For reads, Python runs the tool and returns validated observations to the agent. Escalate if four reads leave insufficient evidence.
5. **Approve.** The agent proposes restarting `inventory-service`. Python checks the target, allowed action and observed `down` status against RB-001. For every eligible write, Python shows the evidence and prompts the operator. Only explicit approval permits execution.
6. **Execute once.** Python rechecks the approved plan and service state. Changes require reassessment and fresh approval. Save the operation ID with the service update in `services.json` so retries cannot duplicate it.
7. **Verify and report.** Python performs both checks below and sets the final status. The model cannot declare success.

| Check | Pass condition for RB-001 |
|---|---|
| Execution | The approved operation is recorded exactly once for the intended service and action. |
| Recovery | A fresh read shows `healthy` and measured latency below 1,000 ms. |

Resolve only when both pass. Otherwise record the failure and escalate without repeating the write. Retry a transient read failure once. Stop safely on invalid data.

## Evidence and tests

Save progress in `state.json`. Log decisions, sources, calls, approvals, errors and outcomes throughout in `audit.jsonl`. Generate `report.html` for each completed run.

Test missing input, category mapping, rejected or stale approvals, tool failures, replay and failed recovery after a successful write. Demonstrate with a real LLM. Include sample data, setup instructions, test evidence and an HTML As-Built handover.

Later, n8n can deliver approval requests and notifications. Python retains all enforcement.
