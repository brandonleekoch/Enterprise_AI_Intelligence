# Observability and service objectives

The private oversight-1 JSON report includes readiness, agent inventory, operational health, workflow interruptions, traces, review status, policy history, risk records, denials, incidents and financial assessment references. Use report --actor audit --csv with a fresh destination for long-form field paths and JSON values. Existing FastAPI probes continue to report application health and readiness. The private report separately indicates a verified governance store and the count of agents available for admission. A missing database, invalid policy or broken integrity chain fails the service request.

## Trace and event contracts

An execution event records actor, action, affected resource, outcome, timestamp, unique ID, policy and configuration versions and correlation ID. Trace fields link task execution, graph UUID, retrieval request, assessment and evaluation. Managed traces use a request correlation ID. Replayed traces use the source benchmark ID. Each assessment binds pricing fingerprint, source batches, monitor status and financial references. Request IDs and individual evidence references stay in logs and traces. Aggregate dimensions are bounded by six agent types and three provider modes. No prompt, generated explanation, private answer, document body or API key belongs in events.

The local SQLite audit table is an ordered structured event stream. Verify with audit --actor audit. The chained SHA-256 digest covers the previous digest, sequence number, event and current state fingerprint. Each write transaction also updates the head and state together. Verification checks sequence continuity, each digest, current state and head. The chain is append-oriented and tamper-evident under the trusted-host assumption. External immutable checkpoints would be needed to detect a complete rollback or malicious reconstruction.

## Illustrative rolling objectives

Default window is 24 hours of UTC execution start times, excluding future events. Minimum sample is five per indicator. Thresholds are policy choices. A critical evaluation immediately raises an alert even with sparse data.

|Indicator|Numerator / denominator|Objective|
|---|---|---|
|Execution success|Succeeded / recorded runs|≥99%|
|Completion|Independent completed check when available, otherwise execution completion / runs|≥98%|
|Error rate|Non-success / runs, reported via error_free complement|≤1%|
|Latency|Runs at or below 2,000 ms / runs|≥95%|
|Evaluation coverage|Independent pass or fail / runs|≥95%|
|Critical evaluation rate|Gated evaluations / reviewed runs, reported via critical_free|0%|
|Critical incident fraction|Critical incidents / incidents opened in the window|0%|

Good-event error budget remaining equals observed good count minus target times sample size. The incident budget uses allowed critical events minus actual critical events. Negative values indicate overspend. Small samples are marked insufficient. An evaluation gate does not manufacture an incident. A human administrator records investigated incidents separately.

Throughput counts completed executions per window hour. Retry rate counts runs with any retries per run. Totals include reported counts and means to expose missing observations. Provider timing and usage in mock mode are simulated. Wall-clock latency and retrieval elapsed time come from run records. Missing costs remain null. No CPU, memory or external infrastructure measurements are inferred. Repeated tasks across configurations count as separate executions. Use compatible analytics cohorts for statistical comparisons. Assessment imports run the Milestone 7 sustained-change monitor, with the same minimum support and gap rules.

Trace retention defaults to 90 days. Run retention --actor steward to remove expired trace rows from the current snapshot. This operation preserves minimal audit and risk records. It does not erase original journals, backup copies, SQLite free pages or exported reports. Manage those separately. The local full-chain read and snapshot write favor inspectability over throughput.
