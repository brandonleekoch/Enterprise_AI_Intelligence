# Milestone 4 validation

## Controlled comparison

The final local comparison used the published seed-42 syn-1 development profile and only its development partition. For each of four objectives, three matched selections took successive case ranks. Both widths processed identical tasks. Run order alternated by rank. Each sample used a new UUID, deterministic supervisor, default budgets except concurrency, simulated ops-sim-v1 provider and a fresh local SQLite history. Benchmark-only review decisions were explicitly marked as simulated and applied only to new mock workflows. No validation or held-out outcomes were accessed.

|Measurement|Sequential, width 1|Parallel, width 3|
|---|---:|---:|
|Completed workflows|12/12|12/12|
|Agent executions|42|42|
|Provider requests|42|42|
|Successful tool reads|129/129|129/129|
|Retries|0|0|
|Human review interruptions|3|3|
|Work steps charged|138|75|
|Simulated tokens|4,722|4,722|
|Simulated micro-USD|0|0|
|Total elapsed ms|10,110.62|7,793.51|
|Median workflow ms|787.96|605.44|
|Nearest-rank p95 ms|1,312.81|987.73|

This measures wall time from workflow creation through completion, including local database startup, worker input loads, checkpoint I/O and simulated review turnaround. With 12 measurements per mode the p95 is the sample maximum. A preliminary run took 17.81 s and 13.23 s in total respectively. Machine load and caching affect these small measurements. Parallel mode used less elapsed time in both samples. Do not extrapolate to production scale or live inference. No model performance, accuracy, savings or independent correctness estimate was calculated.

Reproduce from the repository root after syncing the environment. Use new output paths.

```bash
source .venv/bin/activate
python -m intelligence.synthetic generate data/generated/bench-source --profile development --seed 42
python -m intelligence.synthetic.publish data/generated/bench-source data/generated/bench-input
python -m intelligence.orchestration.benchmark data/generated/bench-input artifacts/benchmarks --samples 3
```

## Recovery and safety observations

- Four of four controlled stops after planning, scheduling, worker execution and collection resumed through completion without duplicate worker starts. A separate subprocess exited with code 71 after the first durable child commit and before graph acknowledgement. Restart reused that child and completed both tasks.
- The before-commit failure test left an unresolved intent and stopped for review. The after-commit failure test recovered the artifact without replay. Deleted checkpoints and concurrent writers were rejected.
- A rate-limit fixture recovered two agents with two retries and four total attempts. Another fixture exhausted one shared retry and blocked dependent work. Routine benchmark runs contained no provider faults.
- A financial workflow resumed from a scheduled checkpoint across two non-root Docker invocations without network access. Three child runs completed with three mock requests. The image lacked synthetic and evaluation packages. The Docker VFS backend needed additional temporary space during validation.
- Dedicated tests cover scope and DAG violations, invalid model directives, malicious handoffs, same-case provenance, actual parallel overlap, unavailable task types, exact financial deduplication, budget exhaustion, cancellation and stale or modified decisions. No live provider was called.

The complete local suite passed 100 tests, including 31 orchestration tests and 69 regressions. Ruff lint and format, strict mypy, tracked-file secret scanning and pip-audit passed. No live-provider credentials were required. Run `bash infra/check.sh` for the same smoke-only checks as CI.
