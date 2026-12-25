# Milestone 6 validation

## Reproduction

After the locked environment setup, use fresh folders and run the following from the repository root. All operations use the development partition. The stress scenario uses a separate synthetic smoke population. Use the report and compare commands in the [walkthrough](evaluation.md) with the returned UUIDs.

```bash
python -m intelligence.synthetic generate data/generated/review-dev --profile development --seed 42
python -m intelligence.retrieval --folder artifacts/doc6 generate --profile development
python -m intelligence.retrieval --folder artifacts/doc6 --index artifacts/knowledge6.sqlite index
lab=data/generated/review-dev
python -m intelligence.evaluation benchmark "$lab" --rounds 5
python -m intelligence.evaluation benchmark "$lab" --rounds 5 --index artifacts/knowledge6.sqlite
python -m intelligence.evaluation benchmark "$lab" --rounds 5 --index artifacts/knowledge6.sqlite --coordinated --simulate-review
python -m intelligence.synthetic generate artifacts/review-stress --prevalence 0.85 --correlation 0.7 --severe 0.5
python -m intelligence.synthetic validate artifacts/review-stress
python -m intelligence.evaluation benchmark artifacts/review-stress --rounds 10 --coordinated --simulate-review
```

The measured development lab used seed 42, syn-1, 36 months and the default 0.26 prevalence, manifest prefix 24be2fa69. The stress manifest starts with 4e61d9c37. The kb-1 development snapshot starts with 818089f68672. JSON serialization of default numeric settings can affect a regenerated manifest fingerprint. Re-evaluate saved artifacts against their original lab. Independent-1 with ops-review-1 and a 90-point threshold was used throughout. All model calls used ops-sim-v1. The embedding space was hash-test. No external inference was measured.

## Results

|Configuration|Eligible|Attempted / completed|Pass / fail|Mean score|Mean / median / p95 ms|Simulated tokens|
|---|---:|---:|---:|---:|---:|---:|
|Individual baseline|50,000|30 / 30|30 / 0|100|5.33 / 5 / 12|3,272|
|Individual with knowledge|50,000|30 / 30|30 / 0|100|56.03 / 47.5 / 123|7,472|
|Coordinated with knowledge, children|50,000|30 / 30|30 / 0|100|114.47 / 111.5 / 196|7,607|
|Same coordinated workflows|5 selected|5 / 5|5 / 0|100|1,380.4 / 1,497 / 1,689|7,607|
|Stress, children|600|60 / 60|59 / 1|99.08|7.33 / 6 / 13|6,992|
|Same stress workflows|10 selected|10 / 10|9 / 1|95.5|532.9 / 541 / 663|6,992|

Parent usage repeats the corresponding child totals. All costs were simulated zero. All groups had zero execution failures, retries, incomplete and unverifiable records. All workflow continuations were simulated, one in the knowledge cohort and fifteen under stress. Wall time includes local contention and graph checkpointing. These single measurements do not establish throughput or semantic AI quality.

Each matched configuration contained five tasks per role. Findings had TP 3, FP 0, FN 0 and TN 122 per configuration. Precision, recall and F1 were 1.0 on just three positive classes. Escalation and evidence validity were 30/30, abstention 1/30, critical and compliance errors 0/30. Each knowledge configuration returned valid citation sets, historical policy checks and authorized evidence for 30/30 runs. Interpretation support remained unverified. The matching operational scores do not demonstrate an accuracy benefit from retrieval.

Under stress TP was 32, TN 218 and FP and FN zero. Evidence checks and escalation passed 60/60. Eleven tasks abstained or requested more information. Ten of those dispositions were correct. Overall accuracy and appropriate uncertainty handling were 59/60. A critical compliance failure affected one child and one of ten workflows. A support conflict was correctly referred for review. The evaluator distinguishes this from contradictory conclusions about the same evidence.

## Example scorecards

|Subject|Accuracy|Completeness|Grounding|Compliance|Reliability|Risk|Points and status|
|---|---:|---:|---:|---:|---:|---:|---|
|Development invoice 5f76c138|1|1|1|1|1|1|100 pass|
|Stress compliance f88f4ed3|0|1|1|0|1|0|45 fail|
|Containing workflow, stress round 5|0|1|1|0|1|1|55 fail|

Task f88f4ed3-ae4e-3e5b-f299-2e628594bdf3 detected both missing documentation and an unauthorized approval. It recommended requesting evidence and returned insufficient. OPS-1 requires flagging the established unauthorized approval despite a missing receipt. All six executions completed. The workflow inherited the critical failure. This operational behavior is preserved for regression analysis.

The reviewer replayed 150 recorded agent outputs and 15 workflow snapshots with matching evaluation identities. Both Docker images ran as UID 10001 without the synthetic or evaluation packages, data or artifact directories. A separate network-disabled coordinator benchmark used a read-only smoke scope and knowledge index and produced six child assessments plus a workflow assessment. Local same-user execution provides weaker isolation. Validation, held-out and adversarial performance remain unmeasured.

## Automated validation

The local locked check script passed Ruff lint and formatting, strict mypy, 143 tests in 27.43 seconds, tracked-file secret scanning and the dependency audit. The audit reported no known vulnerabilities. The 15 additional cases cover all six roles, exact cents, false findings, authorization, forged evidence, missing truth and index, malformed judgments, human disagreement, historical replay, CLI exports and workflow handoff or review failures. The unchanged CI workflow uses smoke fixtures. See the pull request for its hosted result.
