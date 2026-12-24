# Workflow orchestration · coord-1

## Reproduce an enterprise review

Start from the repository root with uv and Python 3.12. Use new output directories. The trusted publisher prepares only development inputs. The graph receives neither the original dataset root nor label files.

```bash
uv sync --locked
source .venv/bin/activate
python -m intelligence.synthetic generate data/generated/lab4 --profile smoke
python -m intelligence.synthetic.publish data/generated/lab4 data/generated/ops4
flow() { python -m intelligence.orchestration "$@"; }
flow list
flow select enterprise
flow plan enterprise
mkdir -p artifacts
flow run enterprise --concurrency 3 --stop-after schedule > artifacts/start.json
wid=$(python -c 'import json; print(json.load(open("artifacts/start.json"))["state"]["identity"]["workflow_id"])')
flow inspect "$wid"
flow resume "$wid"
flow events "$wid"
```

Inspect the JSON. The first checkpoint after scheduling contains reservations. Resume dispatches eligible tasks. In a full enterprise plan, three independent cases can start together. A reconciliation result gates compliance on that case. Support precedes its history report, and invoice review precedes its paired intake quality check. Follow the review instructions below if interrupted. Then export the result to a new file.

```bash
flow history
flow export "$wid" "artifacts/$wid.json"
```

Use `flow child WORKFLOW_UUID TASK_UUID` to retrieve the original agent-run-1 record. To restrict a run, pass one or more `--task TASK_UUID` arguments to select, plan or run. An explicit list replaces automatic selection. IDs must already exist in the export and suit the objective. Omission of a capability produces a coverage gap and review. Use `--scope DIRECTORY --history DIRECTORY` before the command to change the defaults data/generated/ops4 and artifacts/workflows. The original `python -m intelligence.agents` CLI remains independent.

## Human decisions

Inspect state.review, the proposed action, reasons, current results and evidence. An unresolved review cannot be bypassed with resume. Copy the binding from the current state only after inspecting the proposal.

```bash
flow review "$wid" continue --binding "$binding" --reviewer "$reviewer" --reason "$reason"
# Alternative for an open proposal
flow review "$wid" reject --binding "$binding" --reviewer "$reviewer" --reason "$reason"
# Separate cancellation command
flow cancel "$wid"
```

Continuation permits remaining read-only analysis or closes the current result. It cannot raise budgets, repair missing data, certify findings or approve business actions. A budget acknowledgement closes as budget_exhausted. Rejection cancels. A subsequent pause needs a fresh decision. Each binding hashes the workflow identity, request, plan, progress, earlier decisions, other state, reasons and action. UUID, binding, timestamp and outstanding interrupt are checked. The operator supplies a local reviewer name and short non-sensitive reason. No authentication is implied.

High severity always pauses. Use `--threshold medium` for a stricter policy. Missing capabilities, conflicting or insufficient evidence, failed workers and exhausted budgets also pause. Routine escalations such as urgent service may be recommendations without a pause. A completed workflow can still contain unresolved business issues. A partial result retains successful records when coverage or execution failed. Never treat completion as an evaluation score.

## Scenarios and case identity

|Objective|Capabilities|Default coordination|
|---|---|---|
|financial|Invoice, reconciliation, compliance|Invoice runs independently of the settlement case. Compliance follows the settlement review.|
|data|Quality, reporting|Independent cases. A quality problem cannot be attributed to the unrelated reporting case.|
|customer|Support, quality, reporting|Service review gates same-case reporting. Quality stays with its own case.|
|enterprise|All six|Three two-stage case chains with bounded fan-out and a join after each wave.|

The seed-42 development export has 25,000 cases. Inspection of the authorized tasks found 8,226 invoice/quality pairs, 8,386 reconciliation/compliance pairs and 8,388 support/report pairs. No case contains six tasks. Default routing ranks cases by the number of eligible siblings, then case and task for reproducibility. It selects one existing task per capability. Identifiers order work and establish relationships only. They are never supplied as predictive features. Supplied task subsets create dependencies only for included siblings.

The supervisor proposes a deterministic policy-first order. Optional `--assisted` asks the same provider to choose one of two valid topological plan templates, policy-first or service-first. The mock chooses the first. No raw task IDs, business documents or tool requests are accepted from the planner. Extra fields, unsupported choices, altered assignments, unauthorized agents and invalid edges fail validation. Only the supervisor constructs the final DAG. Failed assisted planning ends the workflow. There is no fallback to a different model. The plan CLI previews the deterministic order without a provider call.

## StateGraph transitions

```mermaid
flowchart TD
    Start([START]) --> Plan[Authorize and plan]
    Plan --> Schedule[Select ready tasks and reserve]
    Plan --> Review[Human interrupt]
    Plan --> End([END])
    Schedule -->|Send per ready task| Worker[Independent scoped worker]
    Worker -->|barrier| Collect[Validate and reconcile effects]
    Collect -->|pending| Schedule
    Collect -->|material issue or failure| Review
    Schedule -->|limit| Review
    Review -->|Command resume| Schedule
    Schedule --> End
    Review --> End
    Collect --> End
```

The graph uses a typed channel containing the serialized Pydantic Frame plus an additive completed-slot channel. Only the coordinator changes plan and budget state. Workers return completion keys, with each artifact persisted before the barrier. LangGraph schedules concurrent Send nodes. Each worker builds its own Host, in-memory DuckDB connection, registry and adapter. The join validates one receipt per allocation and merges in plan order. The plan and live authorization are checked again on recovery.

The initial state is pending. Planning can fail or cancel, request review, or proceed to scheduling. Scheduling marks running, blocks successors of failed prerequisites, pauses on exhausted capacity, dispatches a wave or terminates. Workers can only proceed to collect. Collection can loop to scheduling, pause or terminate. Review can continue to scheduling, finish, cancel or acknowledge exhaustion. Terminal statuses are completed, partially_completed, failed, cancelled and budget_exhausted. The graph has no transition from terminal states back to an agent. Invalid state or storage corruption stops processing outside this normal path.

## Messages and consolidation

Handoffs bind one completed child run, both task IDs, originating and receiving capabilities, same case, review reason, requested analysis, issue codes, evidence digests and time. Each edge is checked against the plan and source artifact. Follow-up analysis receives priority when findings or incomplete evidence warrant it. Revisions can prioritize or block work only within the original authorization. The receiving provider sees only validated issue codes, origin and reason. It never receives another agent's inputs, prose or broader permissions.

Briefings retain operational metrics, priorities, uncertainties and source executions by case. Coverage is reported both across the requested capability set and per case. Observations deduplicate by case, classification, normalized source set, expected value, observed value and signed discrepancy, retaining execution IDs. Different expectations for the same evidence and issue are surfaced as conflicts. Related but nonidentical findings remain separate. No loss total is computed. Recommendations prioritize material and uncertain evidence. Narrative counts are deterministic.

## Budgets and providers

Use `flow run --help` to see all settings. Defaults are six executions, twelve provider requests, two retries, depth two, 64 work steps, concurrency two, 300 elapsed seconds, 50,000 tokens and zero micro-USD. Up to 24 tasks and six concurrent workers are configurable. One work step covers planning, then three per wave cover scheduling, parallel processing and reconciliation. Review and termination are control operations outside that allowance. LangGraph also has a 512-step recursion safety limit. Parent and child constitute depths one and two. No edge can create deeper delegation in these four scenarios.

The supervisor checks the budget before dispatch. Parallel allocations reserve worker slots, request attempts, retry capacity, tokens and estimated cost. The join releases unused reservations and charges actual reported usage. A planning call consumes one request, plus its reported tokens and estimated cost. The mock reserves 1,024 tokens per attempt. Live estimates use 8,192 tokens times the higher configured input/output rate. A finite cost budget denies unpriced calls. Reservations are conservative admission estimates, not server-enforced token or billing guarantees. Failed attempts may have unreported usage. Inspect unreported_usage and unsettled reservations. Reported overruns block more dispatch. The clock includes review waits. Cancellation and duration are cooperative at graph and request boundaries. Already running calls may finish.

Mock is the default. The optional Ollama and OpenAI paths require `--provider`, `--model` and `--live` with rates `--input-rate` and `--output-rate` in USD per million tokens plus sufficient `--micro-usd`. Choose an explicit zero rate for an unpriced local test only if justified. Live use requires separate authorization. [Provider constraints](agents.md) apply. Do not expose model credentials in CLI arguments. Transient worker timeouts, availability failures and rate limits can retry within the shared cap and per-worker limit, up to three retries, with exponential delay on real providers. Invalid output, tool failures and invalid inputs stop the assignment. The supervisor planning call has a single attempt. No automatic replay of an unresolved effect is permitted.
