# Statistical methodology for analytics-1

## Estimands and eligibility

Profiles use the latest execution event per task, breaking ties by evaluation ID. Retain original observation counts. Workflow identity for matching combines objective and task membership. Accuracy, completed execution, critical gate, rule compliance, grounded evidence, execution failure, abstention and correct escalation are fractions of known binary outcomes for the respective check. Compliance measures conformance. A decrease signals more violations. Escalation accuracy measures agreement with expected handling. Evidence uses the independent grounding dimension and cannot establish semantic truth.

Coverage counts pass or fail judgments over selected tasks where selection is available, otherwise observed unique units. The source manifest also reports the wider eligible population. Selection gaps differ from missing scores, incomplete cards and unverifiable cards, each measured separately. Finding-level micro precision = TP/(TP+FP), recall = TP/(TP+FN), F1 = 2TP/(2TP+FP+FN). Undefined fractions remain null. A high mean cannot clear a critical gate.

Distribution summaries use observed scores and milliseconds, linear percentiles (5, 25, 50, 75, 95, 99), IQR = P75 − P25, sample variance and SD. Spearman rank correlation between component mean score and latency uses complete observations, sufficient clusters and variation in both axes. It is descriptive.

## Dependence and uncertainty

Link records sharing any case, workflow instance or task transitively across both arms. Each independent component receives equal weight in inference. Profile point fractions remain task-weighted. Compare the reported interval to its component target when sizes vary. Residual dependence through common operating conditions can still bias intervals.

For independent binary observations use Wilson score limits. With p = successes/n and z the two-sided normal quantile, divide p + z²/(2n) ± z sqrt(p(1−p)/n + z²/(4n²)) by 1 + z²/n. For continuous or grouped estimates use seeded percentile bootstrap quantiles of component means, resampling paired differences together or independent arms separately. Default 95%, 1,999 draws, seed 42. Sparse or degenerate bootstrap samples cannot support reliable bounds. Wilson can still show wide uncertainty for small independent samples. Intervals are marginal and bootstrap coverage can be poor under heavy skew.

## Comparison family

Require compatible populations and homogeneous configurations within each role and arm. Reject repeated task IDs within an arm. Match exact identities with observed values on both sides per metric. Use `--independent` only for independently sampled, disjoint groups without shared components. Disjoint IDs alone cannot prove independence. Include eligible, matched and excluded counts. Require at least 12 components per arm by default (configurable floor 5). This is a screening minimum, not a power calculation.

* Single-observation binary pairs use exact McNemar, a two-sided binomial test on discordant pairs under equal discordance probability. Independent binary rows use Fisher's exact test.
* For continuous metrics and grouped fractions use paired Wilcoxon signed ranks with zero changes omitted, sufficient nonzero differences and symmetric shifts. Its normal approximation is fragile with ties or small samples. It tests location symmetry while the bootstrap describes mean change. Welch's test for independent means allows unequal variances and requires approximately normal sampling means.
* Compare score distributions using the largest empirical CDF distance between component scores. Under exchangeability swap labels inside pairs or permute independent groups, using a plus-one Monte Carlo tail probability. The descriptive bootstrap gap interval is sensitive to ties and boundary bias. Use the permutation test for inference.

Apply Holm step-down adjustment over defined tests in each report. Sort p-values ascending, multiply by remaining family size, take running maxima capped at one. Compare against 1 − confidence. Repeated reports expand multiplicity beyond this correction.

Effects are comparison minus baseline in points, risk differences or milliseconds, with absolute magnitude and relative change when baseline is nonzero. Distribution distance is unsigned. Report practical thresholds separately from significance. A detectable but small effect may be trivial. Large uncertain effects require replication. Null test results indicate unavailable inference. No comparison establishes causality, model superiority or economic benefit.
