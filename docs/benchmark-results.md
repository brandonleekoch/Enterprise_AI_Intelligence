# Synthetic benchmark results · Stage 12A

## Design and development evidence

The [frozen protocol](../infra/validate12.sh) uses syn-1 enterprise, seed 42, 36 months, manifest prefix f13858e39776, kb-1 index c6e1256ec640, ops-sim-v1 mock, independent-1 reviewer and ops-review-1 threshold 90. Every partition used three ranked rounds, six roles per round, with matched standalone and coordinated RAG. Review continuations were simulated. [Freeze and regression details](validation-12.md) explain the separation between review and execution.

Development stress was a separate smoke population with prevalence 0.85, correlation 0.7 and severe rate 0.5. The original revision passed 59/60 children and 9/10 parents. The correction passed 60/60 and 10/10. The regression scored 45 before and 100 after. The separately replayed governance scenario blocks the critical failure even with positive modeled ROI. No approval was issued for the correction.

## Enterprise results by partition

|Partition|Eligible|Standalone passed|Graph children passed|Parents passed|Standalone median / p95 ms|Graph child median / p95 ms|Parent median / p95 ms|Standalone / graph wall s|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|Development|250,000|18/18|18/18|3/3|1363 / 2716|1734 / 5295|11874 / 16096|58.65 / 72.50|
|Validation|100,000|18/18|18/18|3/3|1476 / 3862|2403.5 / 6696|11466 / 14182|71.94 / 90.23|
|Adversarial|50,000|18/18|18/18|3/3|1656 / 3761|4430.5 / 9327|18073 / 22901|110.63 / 117.25|
|Held-out|100,000|18/18|18/18|3/3|1484.5 / 2840|2717.5 / 4515|10703 / 11295|64.98 / 67.81|

Invoice, reconciliation, support, quality, compliance and reporting each passed 3/3 per arm per partition. Accuracy, evidence validity, citation validity and checked metrics each scored 18/18 in each arm. No failed, incomplete or unverifiable cards. The 144 child assessments cover 72 distinct tasks. Parents overlap children. End-to-end throughput was 0.22 child assessments/s including export, startup, retrieval, execution, review and persistence. This measures a local mock pipeline. No live inference benchmark was run. Provider HTTP fixtures cover controlled behavior only.

Selection is purposive and the adversarial partition includes routine controls. The development profile had nine independent components, below the 12-group inference threshold. Three parents make the p95 a sample maximum. No population accuracy estimate or superiority claim is warranted.

## Retrieval

Enterprise index, 128-dimensional hash-test, k=3. Twelve development queries per method, nine positive and three negative. The 48 searches took 57.86 seconds including setup.

|Method|Precision|Recall|MRR|Empty negatives|Unauthorized / returned|Median / p95 ms|
|---|---:|---:|---:|---:|---:|---:|
|Keyword|.370|.833|.833|3/3|0/23|911 / 1160|
|Hash vector|.259|.611|.667|0/3|0/36|1064 / 1293|
|Hybrid|.333|.778|.778|3/3|0/23|1191 / 1776|
|Rerank|.407|.889|.889|3/3|0/23|1336 / 2283|

Both historical top results were correct for each method. Vector-only matching returned irrelevant results on all negative controls. [Reserved hybrid review](../infra/independent_search.py) used the unchanged index. Validation and adversarial each had one positive ranked first and one empty negative. Held-out had one positive ranked first among three returns. Recall was 1 and precision at three was 1/3 on each positive. No role, classification or vault violations among five returned items. These tiny probes do not establish general retrieval quality.

## Analytics, financial and executive checks

The [historical comparison](validation-07.md) measured 30 matched tasks in 15 groups, no accuracy gain and +50.70 ms mean retrieval overhead with a paired 95% interval of +38.97 to +63.10 ms. The injected 28-day scenario shows deterioration from 95.31% to 75%. Recorded one-day data cannot establish a trend.

Financial tests cover exact allocation, negative and positive IRR, zero volume, NPV, payback, adverse and favorable scenarios and fallback. [Base assumptions](validation-08.md) yield modeled loaded ROI 62.85%, NPV $104,209.68 and payback in month 13. No realized savings were measured.

The public replay passed 22/22 development intent, ordered selection and disposition checks, 14/14 numerical and critical-first checks, 1,050/1,050 published citation comparisons, 8/8 unsupported-answer checks and 3/3 pre-provider denials. Repeated citations are not independent questions. No held-out executive question bank was available.

## Scale and public runtime

Linux x86-64, AMD EPYC 9V74 host, two CPU quota equivalents and 8 GiB shared memory, Python 3.12.14, uv 0.13.9, Node 24.22.3, npm 11.19.1 and Chromium 156. Concurrent builds and tests introduced contention. Single wall-clock samples are descriptive.

|Workload|Observed|
|---|---|
|100,000 customers, 500,000 tasks, 1,000,000 transactions|Generation 21.799 s, validation 5.370 s, lab 294,178,236 bytes|
|10,000 publications, 64,902 chunks|Generation 1.251 s, index 7.338 s, SQLite 174,624,768 bytes|
|Development standalone, 18 tasks|Department analytics CLI 7.894 s, finance summary CLI 4.165 s including import and loading|
|Vite build|JS 288.64 kB, 90.88 kB gzip. CSS 20.75 kB, 6.38 kB gzip|
|Offline Docker overview|15,590 gzip bytes. First call 57.95 ms, ten following calls averaged 12.47 ms|
|Default scenario|22,585 gzip bytes. First call 559.93 ms, ten cached calls averaged 11.21 ms|
|Container after five Playwright tests|Server high-water RSS 90,580 KiB. Requested 512 MiB and one CPU. Nested Docker exposed shared cgroup totals, so enforcement was not independently established.|

See [test and security evidence](validation-12.md), [controls](production-readiness.md) and [limitations](known-limitations.md).
