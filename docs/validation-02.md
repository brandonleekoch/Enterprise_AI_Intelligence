# Milestone 2 validation · syn-1

Measured locally with Python 3.12 and DuckDB 2.0.1, seed 42, default settings and 36 months. Each profile ran through generation including label creation and then full validation. Times are single wall-clock observations using Python perf_counter around generate and validate in one sequential process. Peak RSS is the cumulative Linux process high-water mark after each run. Bytes sum regular files, including metadata. These observations are machine-specific.

|Profile|Generate s|Validate s|Peak RSS KiB|Bytes|Payments|QA|Corrections|Injected families|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|Smoke|0.481|0.238|101208|764773|1795|79|58|147|
|Development|4.462|1.315|224464|58649942|149341|5629|4000|13192|
|Enterprise|21.966|6.823|712896|294178236|996687|27838|20056|65384|

The [runbook volumes](synthetic.md) were checked for all three profiles, including one million enterprise transactions and 500,000 tasks. Every task had one reference result, one label, a manual history link and one split assignment. The development CLI replay and Python run produced identical manifests and artifact checksums. Separate reference and partition replays matched their Parquet files byte for byte. Only smoke is used in automated tests.

## Interpretation of the development run

- 13,192 of 50,000 families were selected for injection. Across 100,000 tasks, 8,948 required a finding. These denominators differ because tasks inspect specific evidence. There were 1,148 high-severity cases.
- 4,229 families had both a total discrepancy and a late response. Their binary correlation of 0.834 reflects the configured compound generator. Treating these scenarios as independent would distort uncertainty estimates.
- Mean handling time rose from 19.32 to 58.33 minutes across complexity levels 1 to 3. The associated simulated error rates were 4.16% and 13.21%. Of 5,629 simulated QA findings, 4,000 had a correction.
- The first and final quarters have shorter active windows due to processing delays and calendar boundaries. Do not infer a demand trend from those quarters.
- The [aggregate report](analysis.md) contains exposure, labor, rework, missing evidence, label distributions and split details. No productivity gain or AI savings can be inferred.

## Scope

The smoke tests exercise the original API, provider and contracts, replay, policy examples, intentional and unplanned defects, manual costs, checksums, partition exports and CLI operations. The Docker image was exercised as its non-root user with generation, validation and the original demo. The local TLS proxy required the optional CA mount described in README.

These cases are stylized. A bounded vocabulary, repeated business templates, fixed case sizes and simulated exception rates cannot establish external validity. The two decision implementations can share policy mistakes. Operational exports require isolation by the host. Additional human review and private challenge data would be required for independent deployment claims.
