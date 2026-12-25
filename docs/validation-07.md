# Milestone 7 validation

## Measured synthetic development histories

The [walkthrough](analytics.md) reads retained Milestone 6 assessments. UUIDs below identify those local histories. Regenerating creates new execution identities and timings. All measurements are mock ops-sim-v1, rubric ops-review-1. RAG used hash-test embeddings. No paid inference or held-out runs.

|Benchmark|History UUID|Units|Connected groups|Accuracy|Mean score|
|---|---|---:|---:|---:|---:|
|Standalone|13a544ef-0f94-4538-84f4-586ce806ea4b|30|15|30/30|100|
|Standalone RAG|6a4ea6d9-bf18-4f8f-a66d-78e7ddb933b2|30|15|30/30|100|
|Coordinated RAG parents|76f518fe-bf4d-4cee-b1e0-6245f082ae77|5|5|5/5|100|
|Stress children|89037b2c-a516-4867-9586-3e740f031cfd|60|10|59/60|99.08|
|Stress parents|same stress run|10|10|9/10|95.50|

The main benchmark selected 30 of 50,000 eligible tasks across six roles. For 30 matched tasks, component mean latency rose from 5.33 to 56.03 ms with retrieval. Difference +50.70 ms, relative +950.6%, paired bootstrap 95% interval +38.97 to +63.10 ms. Signed-rank raw and Holm p both 0.000655. The interval spans the 50 ms practical threshold. Machine conditions and retrieval overhead warrant replication. Constant mock scores provide no evidence of better AI performance.

Coordinated child latency averaged 114.47 ms versus 56.03 standalone RAG (+58.43 ms). Workflow linkage leaves five groups, below 12, so inference is withheld. All measured events span one UTC day. Trends return insufficient_data.

The separate stress population selected 60 of 600 tasks. Task f88f4ed3-ae4e-3e5b-f299-2e628594bdf3 combined unauthorized approval and missing receipt. The compliance agent returned insufficient evidence instead of flagging the violation. Its 45-point result and 55-point parent triggered review. This accounts for the sole child Pareto error. Preserve this case for regression testing. No operational logic changed.

## Illustrative monitoring only

The fixed-seed scenario creates 28 artificial days beginning 2025-01-01 with varying volumes. The engine identified the injected 1,500 ms spike on January 11, the shift after 14 days, and sustained accuracy decline from 95.31% to 75% by January 17. Changing complexity accompanies the decline. There were 18 alert events including repeats after cooldown and one isolated anomaly. The control yielded zero alerts and zero anomalies. These fixtures test detection logic and cannot establish real-world sensitivity or specificity.

## Checks

Local `bash infra/check.sh` passed locked sync, Ruff checks and formatting, strict mypy, 155 tests, tracked-file secret scanning and dependency auditing. Both worker images built. A non-root coordinator ran read-only without networking and lacked analytics, evaluation, synthetic generation, numerical libraries and the artifacts directory. Agent image inspection confirmed UID 10001 and no analytics, evaluation or synthetic package in its layers. Disk exhaustion prevented agent startup validation. Keep reviewer mounts private regardless of image contents.
