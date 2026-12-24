# Independent evaluation

## Boundary today

An Execution with status succeeded can still contain a wrong answer. Its output is untrusted even if a model writes a score inside it. Evaluation is a separate v1 document with run ID, versioned evaluator and criterion, score in [0,1] and at least one evidence URI and SHA-256 digest. No review means unassessed. A score has meaning only within its rubric.

After parsing, call Evaluation.check_against with the corresponding execution and a trusted allowlist of evaluator identities. It rejects different run IDs, unlisted versions and the executing agent's name across all versions. This is an application check. Python objects and caller-supplied names do not authenticate principals. There is no review ingestion endpoint or evaluator today.

## Planned review protocol

1. Snapshot inputs, outputs, tool evidence, benchmark revision and rubric before scoring. Restrict benchmark access to reviewers. Verify evidence digests against immutable storage. Give the authenticated evaluator read-only execution access and exclusive assessment write access. Preserve superseded scores and reasons for re-review.
2. Run deterministic constraints and compare against held-out human-reviewed ground truth. For classification count true positives (TP), false positives (FP, spurious actions) and false negatives (FN, missed actions). Precision = TP/(TP+FP), recall = TP/(TP+FN), F1 = 2TP/(2TP+FP+FN). Report undefined denominators explicitly, per-class counts and macro averages over defined classes.
3. For open responses, blind an independent LLM judge to producer identity, delimit untrusted content, disable tools and require citations. Pin judge, prompt and rubric versions. Compare against double-reviewed samples with adjudication. Report raw agreement and Cohen’s kappa. Calibrate confidence against observed accuracy by bin and escalate disagreement or low confidence.
4. Report coverage as distinct assessed eligible runs divided by all eligible runs per criterion. Predeclare eligibility and track failures, abstentions and missing evidence separately. Publish sample counts and bootstrap confidence intervals grouped by task. Compare fixed benchmark regressions before release and monitor rolling drift within comparable source and task cohorts.
5. Join verified outcomes to run IDs. Compare handling time, correction cost and missed-action losses against a matched baseline. Subtract inference and review costs once. Report uncertainty and selection bias before attributing savings. Require human approval of changes and rerun held-out tests before promotion.
