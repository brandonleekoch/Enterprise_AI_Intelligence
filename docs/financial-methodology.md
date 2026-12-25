# Financial methodology — finance-1

## Attribution

USD Decimal calculations use unrounded ratios and ledger charges at ten decimal places. Forecasts use Decimal precision throughout. The independent reader validates Milestone 6 scores, artifact hashes and task relationships before returning financial facts. The [example book](synthetic-prices.json) is entirely fictional. Supply a new version and basis when changing it.

Match exact provider and model on the UTC execution date, start inclusive and end exclusive. Overlapping applicable tariffs fail. Token prices are USD per million input and output tokens. Request prices are incremental API fees. Only add them if excluded from token prices. Compute uses wall seconds as a proxy. One indexed task incurs an assumed query embedding and retrieval fee. Include corpus build costs in implementation or overhead once. Supply measured network GB by execution UUID in network_gb. Zero unit price explicitly includes that service elsewhere. Zero quantity means no activity. Other missing active charges propagate null through variable cost, TCO and ROI.

The ledger preserves recorded micro-USD and basis. Simulated usage is repriced for planning. A configured provider estimate takes precedence over re-pricing inference. Neither indicates settlement. Retry fees are separate from first-request fees. Unknown retry tokens suppress inference totals. Unmatched planner usage or unknown parent token totals suppress orchestration totals. These safeguards can withhold a full report total even when individual charges are known.

Bill only child runs. Check parent membership and request/token totals. Divide a single orchestration fee and each interruption's review time among children. Attribute each share using the child's labor rate. Agent escalations or reviewer flags assume one separate task review. Configure minutes to avoid overlapping work. Assign the entire monthly book once per represented month and initial costs once per selected cohort. Allocate by equal weights, requests or latency, using equal shares for all-zero weights. The largest weight receives rounding residuals. Check that each dimension reconciles independently. Do not add dimensions or separately priced benchmark arms together. Grouped year totals cover observed months only.

## Productivity and quality

Manual minutes = synthetic handling + linked historical correction. Apply synthetic hourly cents to both alternatives. Human time includes oversight, review, workflow intervention, full manual fallback and additional correction for unproductive tasks. Machine milliseconds never substitute for labor. Recovered hours = (manual − human) / 60. Divide by 2,080 configurable annual hours for equivalent FTE-years. Throughput divides productive units by human hours. Capacity value is the labor difference. Its positive part is potential labor cost avoidance. Neither is added again as a benefit or classified as payroll savings.

A verified task needs independent pass, accuracy, completion and no critical gate. A productive task also needs a passing, accurate, ungated containing workflow if coordinated. This conservative rule assumes full manual replay of failed workflows. Skipped tasks have no recovered capacity credit. Parent counts and critical IDs remain visible. Correct resolution requires a productive true-positive finding without abstention. The unit is one task even with multiple findings.

Variable costs include machine and human work. Divide all variable costs by attempts, completions, verified tasks, productive tasks, verified workflows or resolved exception tasks as labeled. Quality-adjusted rate = productive / attempted. Failed execution cost is the subset with execution failure. Correction cost is a subset of variable expense. Optional exposure per independently failed task requires valuation_basis. Descriptive risk exposure is excluded from benefits. Optional documented_cash requires cash_basis and remains outside ROI. Use fictional evidence only.

TCO = variable + recurring fixed + initial investment. The gross counterfactual is manual labor value. Human fallback costs offset it for failed tasks. Operating ROI = (gross − recurring cost) / recurring cost. Loaded ROI = (gross − TCO) / TCO. Net = gross − TCO. Benefit-cost ratio = gross / TCO. Zero denominators return null.

## Uncertainty and review

Reuse the analytics engine's connected case, task and workflow groups. With at least 12 groups, resample 1,999 times with seed 42 for 95% percentile intervals. Means weight groups equally and omit missing readings. Cost per productive task uses whole-cluster cost and productive count sums in each draw. Withhold this interval for incomplete costs, undefined draws or constant results. Floating point is limited to statistical summaries. Intervals condition on prices, case mix and assumed oversight. They do not estimate pricing uncertainty or causal effects.

Review flags point to ledger evaluations and book versions. Inspect review or inference fees exceeding a quarter of baseline labor value, retries, nonpositive marginal benefit and critical gates. A critical workflow overrides any portfolio expansion signal. Recommendations are deterministic review prompts only.
