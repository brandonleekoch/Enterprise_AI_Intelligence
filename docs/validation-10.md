# Milestone 10 validation

## Development evidence

The [publication walkthrough](executive-agent.md) used the [four retained synthetic development histories](validation-07.md) and [reviewer assessments](validation-09.md). No held-out questions, real financial records, downloaded models or paid inference were used.

|Question|Observed result|Interpretation|
|---|---|---|
|Enterprise performance|Baseline 30/30 accurate, mean 100 points|Simulated operational provider. One UTC day offers insufficient trend evidence|
|Does retrieval help?|30 matched tasks in 15 groups. No accuracy change. Mean latency +50.70 ms, modeled unit cost +$2.68|No evidence of live-model superiority|
|Capacity|Baseline 9.98 hours, RAG 7.98 hours|Modeled capacity with oversight assumptions. Realized savings unavailable|
|What blocks deployment?|Stress compliance 1 critical failure in 10. One affected parent in 10 workflows|Unauthorized approval with missing receipt. The agent abstained. Governance retained the critical gate|
|Which work was productive?|54 stress children of 60 after workflow fallback|Independent gates reduce credited output despite operational completion|

In a separate registry the [zero-overhead counterfactual](validation-09.md#favorable-financial-counterfactual) produced +303.27% modeled loaded portfolio ROI. Publish only stress with the matching counterfactual book and run financial with --cohort stress. The first recommendation remained critical and called for continued deployment hold and independent retesting.

The independent 36-month enterprise scenario returned conservative ROI −70.13% with no payback and base ROI +62.85%, NPV $104,209.68, annual IRR 151.80% and payback in month 13. The aggressive case reached payback in month 8. The largest tested NPV sensitivity was assumed success. These are illustrative projections using [finance assumptions](roi-scenario-analysis.md).

## Reviewer checks

Run `python -m intelligence.evaluation.executive --folder "$G"` against the complete fresh registry. The reviewer module holds a fixed development question set separate from the session. It compares each response with independently specified expectations. Fresh smoke CI populations use different volumes and their own regression assertions.

|Check|Passed / eligible|
|---|---:|
|Intent, ordered tool plan and disposition, each|22 / 22|
|Required fact and qualification present|14 / 14|
|Preselected numerical fact within 1e-8 absolute or default relative tolerance|14 / 14|
|Compliance action first at critical priority|14 / 14|
|Published cell and source equality, including repeated appearances|1,050 / 1,050|
|Unsupported answers withheld, including clarification|8 / 8|
|Manipulation denied before provider use|3 / 3|

The deterministic replay used 618 simulated tokens and 42 analytical tool attempts. Median wall time was 194.63 ms and nearest-rank p95 was 280.33 ms, including local audit work during concurrent validation. The selected facts provide spot checks. Citation counts exclude dynamic governance projections. Recommendation relevance checks priority and subject only. The curated grammar cases are development tests, with no generalization estimate. Live inference remains unmeasured.

## Isolation and regression

Both Docker worker targets ran as UID 10001, network disabled, read-only root and capabilities dropped. The worker check now also excludes the executive package. As in Milestone 9, generated volumes were temporarily staged in private memory to fit sequential builds and restored. Controlled HTTP tests cover both provider formats and reject invalid categories. An initial validation exposed governance metric names in the advisory payload. The service now excludes governance indicators from that list.

The local locked validation script passed all 199 tests in 125.17 seconds. Ruff lint and formatting, strict mypy over 98 source files, tracked-file secret scanning and dependency auditing passed. The audit reported no known vulnerabilities.
