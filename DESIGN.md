# IT Incident Resolution Assistant

The CLI helps an operator investigate and resolve a simulated incident. **The AI chooses what to inspect and suggests a fix. Python checks the plan and only applies it after human approval.**

![Incident workflow](docs/workflow.svg)

## Example workflow

An operator reports “Checkout payments are timing out.”

1. **Intake.** Validate the description and assign a request ID. If the request already exists, resume it or return its saved result.
2. **Understand.** The LLM identifies the affected service and symptoms. Ask for clarification if the service is unclear.
3. **Investigate.** The agent chooses when to search three local runbooks and when to read service health. It finds runbook RB-02 and sees that payment-service is degraded, with 4,500 ms latency.
4. **Plan.** The agent recommends a restart. Python checks that RB-02 supports this action for the observed problem.
5. **Approve.** Show the operator the evidence, target and proposed change. Wait for an explicit yes.
6. **Execute.** Python simulates the restart by updating the service’s JSON record to healthy with 120 ms latency.
7. **Verify and report.** Read the file again. Mark the incident resolved only if the service is healthy and latency is below 1,000 ms. Record the outcome in the audit log and HTML report.

## Safety rules

- The agent can only search runbooks and read service health. Escalate if four calls provide insufficient evidence.
- Validate tool inputs and outputs. Retry a temporary read failure once. Stop safely on invalid data.
- Only Python can restart a service. If the plan or service state changes, require fresh approval.
- Save the operation ID with the service update. After an interruption, check that ID before attempting another write.

## Local files

| File | Contents |
|---|---|
| `runbooks/*.md` | Procedures for outages, high latency and dependency failures |
| `services.json` | Simulated service health and completed operations |
| `state.json` | Request, progress, evidence, plan, approval and outcome |
| `audit.jsonl` | Timestamped decisions, tool calls, results and errors |
| `report.html` | Summary of the incident and verification results |

## How to check the MVP

Automate tests for missing input, correct runbook selection, blocked execution without approval, tool failure, duplicate requests and failed recovery. Use a real LLM for the live demo.

For handover, include sample data, setup instructions, test results, a sample audit log and an HTML As-Built document explaining what was implemented and any differences from this design.

**Later:** n8n can handle approval messages and notifications. Python keeps the same safety checks. The MVP needs no web UI or external infrastructure.