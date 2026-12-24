# OPS-1 reference behavior and benchmark protocol

The six deterministic workflows operate on a complete case bundle. Each task selects one workflow. A missing source artifact or failed validation invalidates the run. Missing business evidence within an otherwise valid bundle is a reviewable condition.

|Workflow|Rule and evidence|
|---|---|
|Invoice validation|Compare two invoices against the order in their family. Require matching order and supplier, distinct invoice numbers, summed quantity equal to ordered units, matching unit prices and net terms, and exact extended totals. Emit duplicate, order, quantity, price, total and terms findings independently.|
|Financial reconciliation|Match each posting by family, payment ID and invoice ID. Compare posting cents to the payment and net paid less signed credits to billed cents when all legs exist. Check bank reference uniqueness. A missing leg leaves insufficient evidence, not proof of an amount error. Validation also checks the per-invoice balance. Equal amounts on distinct references are valid.|
|Customer support|Use offline → availability and urgent (4 hours), charge → billing and standard (48 hours). Exactly on deadline is valid. Missing symptoms yield unknown priority and category, with a conservative 48-hour outer limit. Flag divergent assignments, prior intake references, late responses and the contradictory billing/outage template. Escalate urgent outages even if correctly handled.|
|Data quality|Check required symptom, category enumeration, customer existence, repeated intake reference and contradictory symptom/category pairs. Invalid customer relationships are high severity.|
|Compliance|At or above 250,000 cents each transaction requires a manager. Clerk or delegate below threshold is permitted. Require receipts. A denied register contradicting local signoff triggers review. Report whether any posting requires approval.|
|Operational reporting|For the case, count historical workload, completions, QA errors, corrections and completions within 24 hours. Sum handling and rework minutes. Divide completions and corrections by workload and corrected errors by errors, using null when no errors exist. The analytical report aggregates across families.|

## Adjudication and uncertainty

SQL in workflows.py computes reference decisions. A separate connection in truth.py independently queries persisted source tables and applies Python rules with frozen OPS-1 boundaries. It reads neither the ledger nor reference predictions. Validation compares both paths by task and separately audits raw relationships, dates, amounts and known mutations. Fixed policy examples in tests check edge behavior. Both implementations share a fictional policy and synthetic data assumptions. Agreement is a regression signal, not independently verified real-world performance.

Conflict takes precedence and requires abstention. Missing fields, documentation or unmatched postings require more evidence unless a confirmed unauthorized approval, amount mismatch or duplicate payment exists. Other findings produce a flag. All findings trigger escalation. With no findings accept the case, retaining the urgent support escalation rule. Uncertain cases also allow human review. Confidence 0.5 indicates insufficient or conflicting evidence and 1 indicates a determinate synthetic rule, without probabilistic calibration. Duplicate payments, unauthorized approval, invalid customer relationships and total discrepancies of at least 1,000,000 cents are high severity. Other findings are medium. No finding is recorded as none.

## syn-1 partitions

Order families are allocated by order chronology before routing. Each cohort has distinct customers, staff, vendors and products. Both tasks, their duplicate records, historical rows and all settlement legs stay together. Department and policy definitions are intentionally shared. Task times are strictly ordered across splits. Other business timelines may overlap between unrelated cases. Reusable policy types and text templates recur across cohorts, so this is a test of unseen cases, not unseen language.

|Name|Families|Permitted use|
|---|---:|---|
|development|50%|Design and debug on routine and compound cases|
|validation|20%|Select thresholds and freeze the configuration|
|held_out|20%|Evaluate once after freeze. Do not tune against individual failures|
|adversarial|10%|Stress test separately, including misleading text and clerk-plus-register conflict scenarios|

The adversarial pool contains routine controls too. The misleading text fixture appears only there and can combine with other anomalies. It is inert input. Never execute ticket content. Do not mix profiles or independently shuffled task rows to build a benchmark. Record manifest digest, policy version, partition, model and evaluator version with future results. Use family-level sampling for intervals and track abstention and review coverage separately.

## Access boundaries

Run the CLI as a trusted builder. Use `benchmark --partition` to produce a separate directory. Mount **only that directory** read-only into a separate downstream process, with no workspace, unrestricted SQL, generator source, manifests, labels, ledger, reference files or other cohorts. Use a trusted host adapter to select only task-relevant fields. Keep f, cohort, sequential identifiers and fixture hashes out of predictive features. The operational loader registers only named input files. DuckDB itself can read anything its process can access. Local folders and permission modes are organizational safeguards, not a sandbox. Public seeds and source code make this a reproducible, non-secret research benchmark. A blind evaluation would need separate principals and privately generated cases.
