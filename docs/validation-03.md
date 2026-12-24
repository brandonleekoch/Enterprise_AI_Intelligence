# Milestone 3 validation

## Development sample

Measured on the local Linux machine with Python 3.12 and the locked environment. The source was syn-1 development scale, seed 42, default settings, 36 months. Only development-cohort inputs were published. Each CLI invocation took the first 200 UUID-ordered tasks for one workflow. There was one mock request per task, with no live calls, injected faults, label reads or comparisons to reference decisions.

|Workflow|Runs|Clear|Confirmed findings|Insufficient|Conflicting|Escalations|
|---|---:|---:|---:|---:|---:|---:|
|Invoice|200|174|26|0|0|26|
|Reconciliation|200|194|5|1|0|6|
|Support|200|170|24|2|4|85|
|Quality|200|189|8|3|0|11|
|Compliance|200|180|2|15|3|20|
|Reporting|200|200|0|0|0|0|

- Simulated provider ops-sim-v1 completed 1,200 of 1,200 runs. All 1,200 outputs passed structural validation. All 3,600 tool reads succeeded. There were zero provider errors in this sample.
- Median execution latency was 5 ms and nearest-rank p95 was 8 ms. These are host timings with simulated inference. They exclude dataset startup and artifact writes. Real inference latency, quality and cost were not measured.
- 148 runs recommended escalation (12.33%). 28 deferred conclusions (2.33%), including 21 insufficient-evidence cases and seven conflicts. Urgent support cases can escalate without a finding. Counts describe operational behavior, not semantic correctness.
- Ollama and OpenAI used controlled HTTP fixtures only. Fixtures exercise payloads, model identity, token parsing, cost math, timeouts, rate limits and malformed or unsupported outputs. No live performance sample exists.

## Reproduce

In an activated, synced environment use new output directories. These commands produce local research artifacts. Identifiers and timings change on replay.

```bash
set -euo pipefail
python -m intelligence.synthetic generate data/generated/dev3 --profile development --seed 42
python -m intelligence.synthetic.publish data/generated/dev3 data/generated/ops3
mkdir -p artifacts
for workflow in invoice reconcile support quality compliance report; do
  python -m intelligence.agents --history artifacts/measurement batch data/generated/ops3 "$workflow" --limit 200 --requests 200 --emit-records
done > artifacts/sample.jsonl
python -m intelligence.agents.measure < artifacts/sample.jsonl
```

The summarizer checks a single mode, model and scope, revalidates records and rejects duplicate run IDs. Invalid envelopes stop summarization. Output validity counts successfully validated business results among dispatched runs, including failures in the denominator.

## Sample observation

Run `ba38f221-a963-44d6-a7a9-e312070a46dc` reviewed task `0090f272-2d22-d73f-c42b-7cc38f5dd3a2`. The invoice agent flagged a total of 30,502 cents against a calculated 29,976 cents, a signed difference of +526 cents. The finding cited orders/24124, invoices/48248 and policies/OPS-1 and recommended recalculation. This is a simulated operational record. It is not a verified accuracy claim.

## Regression and security checks

Run `bash infra/check.sh` for the complete locked suite. The agent tests use generated smoke inputs and controlled HTTP mocks. They cover rejected cross-task reads, out-of-scope resources, wrong partitions, role-changing text, invented evidence, output tampering, exclusive history writes, schema violations, error classifications, CLI commands and regression against v1 contracts. The development performance loop is intentionally outside CI. See [security documentation](security.md) for the separate Docker check and platform limits.

Local verification passed all 69 tests, including 29 agent cases and the previous 40 regression cases. Ruff, strict mypy, tracked-file secret scanning and pip-audit passed. Both Docker targets built using the local CA mount. The agent image defaulted to UID 10001 and contained neither synthetic nor evaluation packages. The isolated wrapper completed two support runs and four tool reads with network disabled and read-only inputs. The API image ran the original echo demonstration. The host's Docker VFS driver initially exhausted disk space. A scratch stage now collects the allowlisted modules before copying them into the runtime image.
