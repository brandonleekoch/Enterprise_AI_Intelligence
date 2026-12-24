# Synthetic enterprise lab · syn-1

The fictional **Unit F6** operates an internal shared-services desk for purchases, settlements, requests, quality, compliance and reporting. All master records use fictional numeric keys. No person names, company directories, external text, APIs or imported business datasets are used. Finance, Business Operations, Procurement, Customer Support, Compliance and Data Management supply cross-trained staff. The scenario groups activities into purchase families for controlled experiments. It does not model a particular sector.

## Reproduce

From the repository root use Python 3.12 and the committed uv lock. Allow about 1 GB of free memory plus headroom and temporary disk for enterprise generation. Use a local private directory. Each destination must be new, including after an interrupted run.

```bash
uv sync --locked
lab() { uv run --locked python -m intelligence.synthetic "$@"; }
lab generate --help
run=data/generated/reproduction
lab generate "$run" --profile development --seed 42 --months 36 --prevalence 0.26
lab validate "$run"
lab benchmark "$run/operational" data/generated/split-replay.parquet
lab reference "$run/operational" data/generated/reference-replay.parquet
cmp "$run/benchmarks/splits.parquet" data/generated/split-replay.parquet
cmp "$run/reference/decisions.parquet" data/generated/reference-replay.parquet
lab benchmark "$run/operational" data/generated/dev-inputs --partition development
lab report "$run" > data/generated/reproduction.md
diff -u docs/analysis.md data/generated/reproduction.md
```

For a sensitivity run change the destination and supply e.g. `--correlation 0.5 --complex-rate 0.4 --minutes 25 --hourly-cents 4800`. Config values are validated before generation. The same seed, profile, configuration, code and locked engine on the same platform define a replay. The manifest records version, engine, configuration, lineage, row counts, Parquet schemas and file SHA-256. It is written last. Compare manifest hashes out of band for trusted replay. These are unsigned checksums.

|Profile|Customers|Vendors|Employees|Orders and tickets each|Invoices and tasks each|Transactions|
|---|---:|---:|---:|---:|---:|---:|
|smoke|120|24|60|600|1,200|1,800|
|development|25,000|250|500|50,000|100,000|150,000|
|enterprise|100,000|1,000|2,500|250,000|500,000|1,000,000|

## Generation

Each deterministic uniform draw hashes seed, purpose and row key into a million midpoint bins. Fixed routing and calendar functions also use stable row keys. DuckDB version changes may change hashes. The calendar begins 2022-01-01 and spans 6–240 months, default 36. Stratified order dates reserve time for processing and gaps between cohorts. Requests occur 24 and 25 days after opening with minute jitter. Dates in adjacent splits refer to distinct families. Static master data is scoped to one cohort. Selection weights lower local indexes more heavily using a uniform draw raised to 1.35.

One family has an order, two billings, three or four posting legs, a service ticket, two historical manual runs and two review tasks. The order and service desk share a case key. A case is a controlled grouping, not proof that a payment caused a ticket. Cross-trained employees handle manual work. Goods and services use integer catalogue cents. Each bill covers half the quantity before mutations. Installments split at 25, 40, 50 or 60 percent, with the residual cent on the final leg. A 15% draw applies a legitimate 50-cent credit to the second bill. Separate references allow equal-valued installments. Net terms are 30 or 45 days and early settlement is allowed.

## Controlled injections

`--prevalence` (0.26) selects families. A uniform primary draw selects one of 20 scenarios. The private ledger records selected families with overlapping Boolean flags. Flags describe attempted mutations, not policy decisions.

|Area|Primary mechanisms|
|---|---|
|Invoice|Repeated business number, total skew, invalid order link, net term change, excess quantity, price markup|
|Settlement|Omitted payment record with posting retained, reused bank reference, nonexistent payment link, amount skew|
|Support and quality|Incorrect classification, late response, null symptom, invalid customer, ambiguous evidence, invalid category, prior event reference|
|Compliance|Clerk signoff, missing receipt, conflicting register|

Conditional on selection, `--correlation` (0.32) adds total, SLA and receipt problems together. `--severe` (0.08) adds a 1,000,000–5,999,999 cent discrepancy and clerk approval. A clerk below threshold is allowed. In the adversarial pool a primary clerk case also has a register conflict, and selected cases have a 45% chance of inert misleading text. No text is evaluated as commands. A task need not inspect every anomaly in its family. Rates are stochastic and small runs can omit scenarios. The ledger is used for integrity checks and prevalence analysis only.

## Manual assumptions

The history is a simulated earlier manual pass over the same case, queued ten days before its follow-up task. History contains completed runs, so completion is structurally 100% in generated reports. A QA row denotes an error and a correction row denotes rework. No AI actions are present.

|Option and default|Assumption|
|---|---|
|complex-rate 0.25|Complexity C starts at 1, adds one on this draw and one for compound or extreme cases|
|experience-years 5|Employee years Y uniform over 0.1–1.9 times the parameter|
|minutes 19|Lognormal duration with median parameter × C × (0.8 + 0.6/(1+Y)), log standard deviation 0.42|
|hourly-cents 3800|Rate rounded to integer cents after multiplying by 0.85 + Y/25|
|error-rate 0.06|Probability parameter × C / (1+Y/10), saturating at one|
|rework-rate 0.72|Conditional probability of correcting a QA error|
|correction-minutes 12|Exponential mean parameter × C|
|escalation-rate 0.08|Probability parameter × C, saturating at one|
|impact-cents 45000|Exponential gross exposure per error with mean parameter × C|
|sla-rate 0.91|Probability of a one-hour queue instead of 26 hours. Actual SLA uses completion within 24 hours|

Handling and correction durations round to whole minutes bounded to 1–2,880. Each labor charge uses integer floor division of (minutes × hourly cents + 30) by 60. Exposure is hypothetical, neither realized loss nor savings. These assumptions are adjustable simulation inputs without empirical calibration.
