# Data dictionary · syn-1

Use the per-artifact schema map in manifest.json for exact physical Parquet names and DuckDB types. All event timestamps are timezone-naive UTC in this fictional calendar. Amounts and times use integer cents and minutes unless stated. IDs are integers except UUID task_id and textual policy versions. Keys are local to a dataset. The integer family key f groups a purchase case and is independent of the operator-entered order_id. It remains available when a relationship is malformed.

## Operational Parquet

|Table|Key|Fields and relationships|
|---|---|---|
|departments|id|name of one of six functions|
|employees|id|dept → departments.id, experience in years, cohort|
|vendors|id|terms in days, cohort|
|customers|id|tier in standard, plus or priority, cohort|
|products|id|kind in goods or service, cents per unit, cohort|
|policies|version|approval_cents, urgent_hours, standard_hours, rule text|
|orders|f|vendor_id and product_id → master IDs, ordered_at, quantity, unit_cents, terms|
|invoices|id|f, order_id → orders.f, vendor_id, invoice_no within supplier, issued_at, quantity, unit_cents, total_cents, terms|
|payments|id|f, invoice_id, paid_at, bank_ref settlement identity, cents paid, signed adjustment_cents|
|transactions|id|f, payment_id, invoice_id, posted_at, amount_cents, approver role, receipt Boolean, register_status|
|tickets|id|f, customer_id, opened_at, responded_at, symptom, assigned category, untrusted body, event_ref and optional prior_reference from intake|
|tasks|task_id|f, workflow, history_id pointing to an earlier manual pass, requested_at, policy_version|
|history|history_id|f, employee_id, complexity 1–3, queued_at, completed_at, escalated, handling_minutes, rate_cents per hour, labor_cents|
|qa|history_id|f, reviewed_at, gross exposure_cents for one simulated error|
|corrections|history_id|f, corrected_at, fix_minutes, labor_cents for the correction|

Only prior_reference is normally nullable. A null symptom represents missing or conflicting evidence. A ticket duplicate repeats a supplied prior intake reference rather than duplicating the primary key. No QA row means no simulated manual error. No correction row means no recorded fix. Unresolved links, unsupported category values and other operational defects must match recorded injections. Cohort is an allocation index 0–3, excluded as a prediction feature.

## Restricted artifacts

- **benchmarks/splits.parquet** maps task_id to f and partition_name.
- **injections/ledger.parquet** contains f, part (cohort) and Boolean mutation flags. The [methodology](synthetic.md) explains the draws. Flags can overlap. Unselected families have no row.
- **reference/decisions.parquet** contains task_id, workflow, findings (ordered string list), outcome, escalate (Boolean), nullable priority, recommended_category, approval_required and report metrics (JSON).
- **labels/truth.jsonl** has one object per task. It carries corresponding expected fields plus source_ids (table/family/key selectors or master/policy references), alternatives, classification (first ordered finding or clean), severity, required_evidence (table list), confidence (numeric rubric value), uncertainty and policy_version. An invalid customer selector records the failed lookup. The metrics object describes workload, completed, minutes, errors, fixes, rework_minutes, on_time, completion_rate, correction_rate and rework_rate. Inapplicable outputs are null.
- **manifest.json** is private build metadata. It contains the seed and should never be made available to an evaluated process.

Dataset version applies to all files. Task UUIDs identify a seed, scale, family and task slot. Qualify joins across runs with the manifest digest. The same task IDs can be reused for controlled changes to prevalence or cost.
