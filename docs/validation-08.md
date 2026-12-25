# Milestone 8 validation

## Development observations and conditional estimates

The [walkthrough](financial-intelligence.md) used the four retained [Milestone 7 benchmark IDs](validation-07.md), their original evaluation histories and the lab-1 planning book. All inference was ops-sim-v1 mock. Tokens are reported synthetic usage. Costs and human hours are conditional estimates. No payroll, invoice or live provider measurements exist.

|Cohort|Requests|Input / output tokens|Verified / productive / attempted|Manual / assisted minutes|Recovered hours|Variable USD|USD per productive task|
|---|---:|---:|---:|---:|---:|---:|---:|
|Baseline|30|3,101 / 171|30 / 30 / 30|659 / 60|9.98|39.47|1.32|
|RAG|30|6,186 / 1,286|30 / 30 / 30|659 / 180|7.98|119.78|3.99|
|Coordinated RAG|30|6,321 / 1,286|30 / 30 / 30|659 / 185|7.90|123.29|4.11|
|Separate stress population|60|6,653 / 339|59 / 54 / 60|2,141 / 542|26.65|340.66|6.31|

The matched baseline and RAG arms have 15 case components each. Conditional cost-per-productive-task 95% bootstrap intervals were $0.95–1.74 and $3.82–4.16. Modelled review expense rose from $19.61 to $99.14. Test the review requirement with additional cases before attributing differences to retrieval. Coordinated cohorts had five and ten groups, below the interval minimum. Their verified workflow counts were 5/5 and 9/10.

The compliance regression on task f88f4ed3-ae4e-3e5b-f299-2e628594bdf3 persisted. An unauthorized approval plus missing receipt led to an insufficient disposition. One critical child and its parent failed. Requiring complete workflow success reduces productive credit by six tasks relative to execution completion. Variable cost per individually verified task was $5.77 versus $6.31 per end-to-end productive task. The engine requires critical review regardless of modeled returns. No avoided loss was assigned.

Allocating an entire $45,000 implementation and $2,000 monthly overhead to just the baseline sample yields $47,039.47 loaded TCO. This deliberately illustrates the denominator problem. The sample is not an enterprise monthly volume estimate.

## Separate 36-month illustrative forecast

|Scenario|TCO USD|Net value USD|Loaded ROI|NPV USD|Annualized IRR|Payback / discounted month|
|---|---:|---:|---:|---:|---:|---:|
|Conservative|189,040|−132,567|−70.13%|−120,658|Undefined|None|
|Base|208,070|130,765|62.85%|104,210|151.80%|13 / 14|
|Aggressive|216,878|352,366|162.47%|293,444|506.19%|8 / 8|

The base benefit-cost ratio is 1.63. First-month operating break-even is about 338 attempted tasks. Relative to the base scenario, lowering verified success from 95% to 76% reduces NPV by $105,884 and extends payback to month 33. The dominant ROI and payback sensitivities were success, benefit realization and manual handling time. High annualized IRRs reflect rapid assumed recovery of the initial investment. No deployment decision follows from these examples.

## Validation scope

Local locked checks passed Ruff lint and formatting, strict mypy, 164 tests, tracked secret scanning and dependency auditing. Tests include an actual five-round coordinated synthetic regression fixture, unchanged assessment database, allocation reconciliation, cost and usage gaps, simulated pricing, critical gates, negative and undefined returns, reproducibility and historical conflict rejection. No dependencies, operational policies or worker build instructions changed. Image isolation was inspected from copy lists without a fresh container run. No held-out benchmarks or external inference were used.
