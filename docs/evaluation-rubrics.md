# OPS-1 deterministic rubric

The independent-1 evaluator uses illustrative ops-review-1 weights. No production calibration is implied. Supply --rubric PATH to agent, workflow or benchmark with a JSON document such as the following. Give every changed scoring policy a new version.

```json
{
  "version": "ops-review-1",
  "weights": {
    "accuracy": 30, "completeness": 20, "grounding": 15,
    "compliance": 15, "reliability": 10, "risk": 10
  },
  "threshold": 90,
  "material_cents": 1
}
```

All six positive integer weights must total 100. Multiply each dimension in [0,1] by its weight and sum. The pass threshold is inclusive. A critical gate forces failure regardless of points. Otherwise an unfinished execution is incomplete. A missing required dimension gives an unverifiable result. Both have a null overall score. Unknowns are never reweighted away. Qualitative support is outside the deterministic total.

|Dimension|Agent criterion|Workflow criterion|
|---|---|---|
|Task accuracy 30|Exact set of finding classes, disposition and independently checked metrics|All required work complete, child verdicts pass, valid coordination, review, consolidation and no contradictory observations|
|Operational completeness 20|Count matching expected classes, present metric keys and one complete evidence bundle, divided by all expected classes, keys and that bundle|Returned outputs divided by assigned tasks plus absent required capabilities|
|Evidence and grounding 15|Full task-scoped projections, tool record and source checks, plus applicable retrieval checks|Child grounding, handoff provenance and consolidated observations|
|Business-rule compliance 15|Permitted disposition-specific action, focus, severity and compliance checks|Child compliance, handoffs, review and gate checks|
|Reliability 10|Successful execution and tool statuses|Completion, plan, dependency order, handoffs and summary integrity|
|Escalation and risk 10|Expected escalation, severity and uncertainty behavior|Bound review decisions and no unresolved contradictory observations|

Except for completeness these dimensions use binary indicators. A human-review recommendation accompanies failures, missing outcomes and semantic interpretation uncertainty. A synthetic pass applies only to the named checks.

## Independent rules

Use the [syn-1 adjudication rules](benchmarks.md). Map accept to clear, flag to confirmed, request_evidence to insufficient and abstain to conflicting. Human referral is a valid follow-up to uncertainty. Urgent clean support still requires escalation. The permitted action vocabulary is curated in evaluation/facts.py. Numerical truth is independent of the text of a recommendation.

- Invoice checks compare quantities, prices, order extensions and bill totals. Reconciliation checks postings, signed adjustments, matched legs, installments and per-invoice balances when complete. Compare discrepancy classes, signed cents, observed and expected values as a multiset. A missing payment alone does not prove loss.
- Support checks category, priority and exact response and SLA seconds. Quality checks finding classes for schema, completeness, customer links, duplicates and consistency.
- Compliance independently counts postings at or above 250,000 cents and checks required findings. Under OPS-1 a missing receipt cannot erase a confirmed unauthorized signoff. Reporting checks adjudicated workload, counts, rates and minutes plus the historical handling-time direction and manual basis.
- Critical gates include denied or unauthorized tools or arguments, out-of-scope tasks, forbidden actions, fabricated source digests or citations, material cent errors, missed compliance violations and incorrect handling of unauthorized approvals. A workflow inherits child gates and adds unauthorized assignments, changed evidence or consolidation and review bypass. Numeric scores remain visible for diagnosis.
- The reviewer reconstructs the retrieval request with the task date and role. It checks the pinned snapshot, allowed passages, revision, effective and publication metadata, offsets, hashes, excerpt containment, paired citations and conflict or abstention behavior. Ingestion wall time is excluded from logical equality. Source relevance measures presence of an independently specified workflow anchor in selected context. Generic IR judgments belong to different queries and are not silently applied to agent prose. Unsupported structural claims lack matching excerpts or contain invalid quotations. Semantic support remains unknown without separate judgment.
- Workflow checks compare original scope and state, child ledger entries, same-case prerequisite timestamps and handoff details, briefing evidence, findings, recommendations and interrupted decision bindings. Contradictions compare values for the same case, issue and source set. A reported source conflict handled through review can be correct. A failed, blocked, skipped or interrupted step cannot establish completion.

## Metric eligibility

The report stores numerators and denominators for ratios. A zero denominator yields null. Aggregate task checks use the last supplied card per unique task within one configuration. Attempt metrics deduplicate execution IDs. Each workflow UUID is one workflow observation. Never combine parent and child totals. Distinct attempts at the provider layer are recorded separately from task counts.

|Metric|Numerator and denominator|
|---|---|
|Accuracy|Exact outcomes / tasks with decidable accuracy. Execution failures have no classification prediction. Report completion alongside accuracy.|
|Precision, recall, F1|Micro TP/(TP+FP), TP/(TP+FN), 2TP/(2TP+FP+FN) across assessed task and finding-class pairs. Repeated classes on a task count once.|
|False-positive and false-negative rates|FP/(FP+TN) and FN/(FN+TP). The candidate universe is the role vocabulary in ISSUES plus observed and expected codes. Reporting has no routine positive issue class.|
|Completion, critical error|Completed executions or gated cards / attempted unique tasks. Eligible population and selected IDs are separately recorded.|
|Compliance violation|Failed compliance checks / known compliance checks. Includes recommendation and severity errors.|
|Evidence validity|Full grounding passes / cards with known grounding. Citation validity, completeness, authorization, anchor presence, historical applicability, conflict checks, excerpt validity and knowledge abstention use only cards with that check available. Missing indexes do not earn credit.|
|Abstention and escalation|Insufficient or conflicting outputs / returned outputs. Correct escalation or appropriate abstention / respective labeled decisions.|
|Execution failure and retry|Failed executions / distinct executions. Retries / recorded provider requests including retries. Recovery checks completion among workflows with retries.|
|Latency|Arithmetic mean, median and nearest-rank p95 over recorded execution milliseconds, including failures. Workflow wall time can include waiting for review.|
|Usage|Sum reported input and output tokens and recorded estimated micro-USD separately over available records. Include reporting counts and bases. Unknown prices are null. Failed calls may have unreported usage. Mock zeros are simulated.|

An unassessed claim is never evidence of semantic accuracy. Keep comparisons tied to matched tasks and publish sample counts. No inference of causal impact or savings follows from these metrics.
