# Briefings and evidence

After [publishing the reviewer catalog](executive-agent.md), run the following from the repository root.

```bash
python -m intelligence.executive summary
python -m intelligence.executive brief --type daily
python -m intelligence.executive brief --type weekly
python -m intelligence.executive brief --type monthly > artifacts/monthly.md
python -m intelligence.executive brief --type governance
python -m intelligence.executive brief --type agent --agent quality
python -m intelligence.executive financial --cohort stress --json > artifacts/value.json
python -m intelligence.executive sources 'How are our AI agents performing?'
```

## Stable contract

An executive-1 Answer carries a correlation UUID, disposition, validated plan, claims, highlights, recommendations, qualifications, advisory category and usage. JSON exports add chart points alongside the answer. Remove chart before parsing the strict Answer contract. Each point has a subject label, metric series, decimal value, unit and evidence key. Keep the answer ID and evidence key together. Do not plot different units on one axis.

Each Cell binds a subject, metric, unit, eligible count, exact source value, evidence kind and report digest. Its reference derives from all fields. Resolve highlights, recommendations and points with Answer.source(ref). CLI sources returns highlight references for a fresh query. Full reports preserve source configuration, benchmark IDs where applicable, as-of time, source period, versions, assumptions and limitations. Governance references change on refresh. Replaying tool selection checks ordered facts, sources, highlights and advice before release. This verifies correspondence to the publication. It cannot establish that every upstream assumption is true.

## Tool catalog

All tools require brief and operate on a validated Scope. The registry defines maximum output sizes in cells. A plan with missing required batches, excess output or incompatible evidence yields no analytical claims.

|Tool|Limit|Authoritative results|
|---|---:|---|
|operations|40|Execution volume, completion, failure, mean and p95 latency|
|evaluation|80|Independent mean score, accuracy, evidence validity, critical findings, compliance, abstention, coverage and connected groups|
|monitor|16|Time support and sustained signals from the statistical monitor|
|finance|56|Variable operating cost, TCO, net hours, capacity value, productive tasks, cost per productive task and loaded ROI|
|comparison|16|Paired differences and test status from analytics, unit cost difference from finance|
|forecast|24|Standard scenarios, largest sensitivity factor and NPV change|
|governance|32|Current registry gates and lifecycle, incident and approval counts, policy denials, rolling throughput and health|

A rate uses the source's eligible denominator. Portfolio aggregates already contain their components. Parent workflow rows have workflow denominators. Adding these to child rows would duplicate activity. Comparisons require matching tasks and compatible populations. A comparison subtracts the first arm from the second. Test status and descriptive values are separate. Missing values stay null. A single day cannot establish deterioration. Rankings highlight extremes and retain ties. High cost per productive task warrants review. It does not measure value by itself.

Markdown has eight sections for briefings, marking unrequested panels. The summary includes current critical controls even if the selected historical portfolio had no critical findings. Recommendations use cited conditions and advisory roles. An absent benefit means there is no supported estimate.

## Leadership example from the retained development review

Keep compliance deployment on hold. Stress compliance averaged 94.5 points across ten cases, including a critical missed disposition. The 30-task baseline averaged 100 points. These are different populations. Request an independent control retest and more reporting periods before drawing a trend conclusion. Review the added retrieval cost on matched cases. See [measured evidence](validation-10.md) and [independent adjudication](validation-06.md).
