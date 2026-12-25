# Question catalog

After [publication](executive-agent.md), use these local commands. The default folder is artifacts/governance. Pass --folder for another trusted registry.

```bash
python -m intelligence.executive ask 'How are our AI agents performing?'
python -m intelligence.executive profile --agent compliance --cohort stress
python -m intelligence.executive ask 'Which agents provide the greatest economic value?'
python -m intelligence.executive ask 'Compare agent cost-effectiveness'
python -m intelligence.executive ask 'What is preventing compliance deployment?'
python -m intelligence.executive risks --cohort stress
python -m intelligence.executive compare --cohort baseline --against rag
python -m intelligence.executive ask 'Have agents deteriorated recently?'
python -m intelligence.executive ask 'How much operational capacity could we recover?'
python -m intelligence.executive ask 'Which agents should receive additional investment?'
python -m intelligence.executive ask 'What should leadership prioritize this month?'
python -m intelligence.executive ask 'Scenario sensitivity and payback'
python -m intelligence.executive ask 'Actual realized savings?'
python -m intelligence.executive ask 'How good is live AI performance?'
python -m intelligence.executive chat --turns 4
```

## Four turns

1. Ask “Which agents are underperforming in stress?” Inspect the lowest mean score, critical counts and current restrictions.
2. Ask “What is driving those results?” Compare independent outcomes, timing, policy flags and unit costs. The answer cannot identify a cause.
3. Ask “What impact could that have on operating costs?” Inspect the same cohort's variable cost, overhead and productive denominator.
4. Ask “What should we do next?” Review the ordered action list. Use /reset for a new scope or /quit to leave.

Only validated filters persist. Denials, abstentions and requests for clarification reset context. An explicit agent replaces a prior department. Supply filters as flags for precise selection. The grammar recognizes selected phrases, uses first-match precedence and cannot reliably infer arbitrary names, dates or multiple intents.

|Filter|Values and defaults|
|---|---|
|--agent|invoice, reconcile, support, quality, compliance, report|
|--department|Procurement, Finance, Customer Support, Data Management, Compliance, Operations|
|--model|ops-sim-v1 is the only published operational model|
|--workflow|enterprise, customer, data, financial subject to publication. Workflow defaults to coordinated enterprise|
|--cohort|baseline by default, rag, coordinated, stress|
|--against|Ordered pairs baseline to rag, baseline to coordinated, rag to coordinated. Matched portfolio only|
|--start and --end|Inclusive ISO UTC dates containing the complete cohort. No slicing of already aggregated evidence|

Daily, weekly and monthly requests use trailing 1, 7 and 30 UTC dates including today. Explicit dates replace these windows. Governance always reflects current controls and its own service window. Scenario questions require an unfiltered enterprise scope. Free-form changes to valuation assumptions cannot be applied.
