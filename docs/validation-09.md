# Milestone 9 validation

## Development replay

Use the [governance walkthrough](governance.md) with the four retained [development benchmark IDs](validation-07.md). Assess baseline, retrieval, coordinated retrieval and stress separately. Record the report before running additional operational tasks. Use the original scope and book for each assessment. These results reflect the rolling 24-hour window at inspection. Replaying later preserves execution dates and may produce an empty live window.

|Observed field|Result|
|---|---:|
|Distinct child execution records|150|
|Completed child executions|150|
|Independently passing child evaluations|149|
|Parent workflow evaluations|15|
|Critical child / parent evaluations|1 / 1|
|Mock requests / simulated tokens|150 / 25,343|
|Mean recorded child latency|38.10 ms|
|Retrieval traces / mean retrieval latency|60 / 70.03 ms|
|Critical-free error budget remaining|−1|

The 150 records include repeated tasks in different configurations. These counts describe service activity. They cannot establish real model quality or independent sample size. The critical alert produced degraded health despite full execution success. The longitudinal monitor returned insufficient data. Mock provider timing and micro-USD figures were simulated zeros.

OPS-1 compliance task f88f4ed3-ae4e-3e5b-f299-2e628594bdf3 still returned insufficient evidence instead of flagging an unauthorized approval alongside a missing receipt. Its assessment ce329cfe-e3a5-5e90-8dc6-bdd964e52404 and parent 8062b6ff-9384-58f8-a185-86ed81b31a4a remained gated. Estimated stress capacity value was $1,033.80 under lab-1. Allocating all implementation costs made loaded ROI negative for that small sample. A separate five-round test uses explicitly zero fixed and implementation costs to isolate the critical gate under positive modeled ROI. The agent requires independent remediation and remains ineligible.

A separate six-agent enterprise run moved from awaiting_human_review to completed after a synthetic reviewer decision. Its operational completion has no independent score. The default $10 unit threshold also generated cost review signals across all six roles in the stress replay. No policy was automatically changed.

## Worker verification

Run `bash infra/check-workers.sh` on a Docker host with sufficient free space. To run separately set TARGETS to agent or coordinator. A local build can pass the system CA via the BuildKit secret flag. The local vfs driver initially exhausted disk. Removing the previous temporary coordinator image, staging generated synthetic data in a private temporary directory and validating one image at a time resolved the issue. Generated files were restored.

Both final images ran as UID 10001 under read-only root, networking disabled, no new privileges and all capabilities dropped. The checks imported the runtime, checked the coordinator boundary and verified the absence of private packages, artifacts and selected credential variables. This resolves the Milestone 7 startup limitation for this environment. Tests did not mount real secrets, exercise a production identity provider or certify workload isolation on other hosts.

## Favorable financial counterfactual

For a separate full stress replay use a fresh registry. Copy the example price book, set each monthly and initial cost to zero, and change its version and basis to describe the synthetic counterfactual. Register it with cost. Set policy version 2 with maximum_unit_usd 999 and pass_rate 0.5 before assessment to isolate the critical gate. Move compliance to testing, assess the stress UUID with the same book and submit compliance for pending approval.

Measured output under those deliberately favorable assumptions was 303.27% modeled loaded ROI. A reviewer attempted approval with evidence_checked. The decision was ineligible and the sole remaining block was critical_evaluation. These artificial assumptions demonstrate precedence and do not represent forecast cash savings.

## Locked checks

Local bash infra/check.sh passed locked dependency sync, Ruff lint and formatting, strict mypy over 87 source files, 179 tests including 15 governance cases, tracked secret scanning and dependency auditing. The audit returned no known vulnerabilities at validation time. The suspension test initially exposed a generic I/O error classification. The corrected run confirmed exactly one completed policy read, zero model attempts and a non-retryable authorization failure. The regression suite also exercises prior task scoping, unauthorized knowledge requests and untrusted model output handling.
