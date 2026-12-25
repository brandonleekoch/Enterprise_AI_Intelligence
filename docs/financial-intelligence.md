# Enterprise financial intelligence

This offline module prices synthetic workload histories, checks independent quality gates and projects economics under explicit assumptions. It never bills a provider or changes operational policy.

```mermaid
flowchart LR
  A[Agent runs and workflow snapshots] --> R[Verified analytics reader]
  B[Synthetic manual history] --> R
  C[Independent scorecards] --> R
  R --> L[One ledger row per agent task]
  P[Versioned price book] --> L
  L --> T[Cost attribution and productivity]
  L --> U[Case-aware uncertainty]
  S[Separate scenario assumptions] --> D[Forecast and sensitivity]
  T --> H[(Private finance.sqlite)]
  U --> H
  D --> H
  H --> E[JSON and CSV]
```

## Walkthrough

Use Python 3.12 with `uv sync --locked` and activate the development environment. Reproduce [the four evaluation histories](validation-06.md#reproduction). Set BASE, RAG, GRAPH and STRESS to the four returned UUIDs in that order. Use the same assessment store and keep its scoped Parquet exports and snapshots intact. The default is artifacts/reviewer. Add `--store PATH` for another development store.

```bash
prices=docs/synthetic-prices.json
python -m intelligence.finance summary "$BASE" --prices "$prices" --csv baseline.csv > baseline.json
python -m intelligence.finance summary "$GRAPH" --prices "$prices" > graph.json
python -m intelligence.finance summary "$STRESS" --prices "$prices" > stress.json
python -m intelligence.finance compare "$BASE" "$RAG" --prices "$prices" > comparison.json
python -m intelligence.finance forecast > forecast.json
python -m intelligence.finance scenarios --csv ranges.csv > ranges.json
```

Each summary contains a task ledger and complementary views of the same charges. For selective reporting with optional jq, use the following commands.

```bash
jq '.result.attribution.agent.invoice | {components,net_hours,capacity_value,cost_per_verified}' baseline.json
jq '.result.attribution.workflow | map_values(.tco)' graph.json
jq '.result.enterprise | {variable,tco,economics,quality_adjusted_rate}' stress.json
jq '.result | {npv,irr_annual,break_even_month,discounted_payback_month,annual}' forecast.json
jq '.result | {roi_drivers,payback_drivers,sensitivity}' ranges.json
```

Compare requires matching development tasks, dataset manifest, rubric, partition and mode. Price both arms with the same book. Inspect critical gates before reading economic contrasts. Unmatched or mixed cohorts require separate reports.

## Storage and governance

`--output` selects a private directory (default artifacts/finance). The reports table stores the complete JSON snapshot under a digest of the versioned manifest, with sources, normalized assumptions, pricing, evaluation IDs, input and result fingerprints. Every report includes its ledger or scenario values. Equal snapshots reuse one ID. Changed data or assumptions generate new records. A conflicting stored body fails validation. This is local integrity checking, without cryptographic publisher authentication or tamper-resistant history.

Decimal amounts serialize as strings. CSV uses the analytics long format with analysis ID, field path and JSON value. Choose a new CSV path each time. Restrict access to reviewer-owned synthetic inputs, book and reports. Never share reviewer volumes or financial credentials with workers. The agent and graph image copy lists exclude finance and evaluation. Local filesystem permissions remain the operator's responsibility.

See [methods](financial-methodology.md), [assumptions](roi-scenario-analysis.md) and [validation](validation-08.md).
