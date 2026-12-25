# Statistical performance analytics

## Architecture

Reviewers select explicit benchmark UUIDs. The offline reader opens the Milestone 6 SQLite database read-only and validates the corresponding cards, task exports and execution snapshots. It joins case membership and preexisting synthetic complexity without loading evaluation answer files. Profiles and comparisons separate workflow parents from child agents. A separate analysis history stores input fingerprints, configuration, method versions and reports.

```mermaid
flowchart LR
  A[Read-only evaluation history] --> V[Validate cohorts and lineage]
  B[Scoped metadata and frozen runs] --> V
  V --> P[Profiles and comparisons]
  V --> T[Time windows and monitoring]
  V --> R[Critical gates and risk review]
  S[Illustrative injected scenario] --> T
  P --> H[(Private analytics history)]
  R --> H
  T --> H
  H --> X[JSON and CSV]
```

## Reproduce a report

Use the locked development environment (`uv sync --locked`, then activate .venv). Follow [the four Milestone 6 benchmark commands](validation-06.md#reproduction) and set BASE, RAG, GRAPH and STRESS to their respective returned benchmark UUIDs. Keep their original generated directories, snapshots and assessment store available. The CLI defaults to artifacts/reviewer. Supply `--store PATH` for an alternate assessment store.

```bash
python -m intelligence.analytics profile "$BASE" --by department
python -m intelligence.analytics profile "$GRAPH" --level workflow
python -m intelligence.analytics compare "$BASE" "$RAG" --csv comparison.csv > comparison.json
python -m intelligence.analytics compare "$RAG" "$GRAPH"
python -m intelligence.analytics trends "$STRESS"
python -m intelligence.analytics regressions "$STRESS" --role compliance
python -m intelligence.analytics anomalies "$STRESS"
python -m intelligence.analytics risk "$STRESS"
python -m intelligence.analytics risk "$STRESS" --level workflow
python -m intelligence.analytics scenario
python -m intelligence.analytics scenario --control
```

Select agent or workflow level before comparing. Coordination contrasts match child tasks against standalone tasks. Workflow comparisons require the same objective and task set. Pass multiple compatible benchmark IDs to monitor recurring runs. Profile by role, model, provider, configuration, instruction, version, workflow, batch, complexity, department, risk, period or partition. Department uses the knowledge role map. Complexity comes from synthetic manual history, taking the maximum across workflow tasks. Risk bands group financial controls, service and data, and cross-functional parents. These are descriptive groupings.

Only development histories are accepted. Keep different populations, rubric fingerprints, levels and execution modes separate. Compare version, prompt, model, index or period changes between internally consistent arms. Present live and simulated runs in separate profiles. Multiple simultaneous changes confound attribution.

## Lineage and handling

The command emits one JSON document and persists the report in analytics.sqlite under `--output` (default artifacts/analysis). Use a fresh CSV destination for the long-form field paths and JSON values. Retain the manifest with the result for input fingerprints, benchmark IDs, policy, seed, selected cohort and library versions. Identical inputs reuse the analysis record. Copy the database with SQLite backup tooling. Do not publish raw exports or commit generated data.

Run only against trusted reviewer-owned storage. The adapter checks card identity, scope hashes and run linkage. Digests detect accidental changes and cannot authenticate a hostile publisher. Restrict directories and exports to reviewers. Never mount the assessment store, benchmark answers or analytics directory into agent or coordinator containers. No model calls occur here.

See [inference](statistical-methodology.md), [monitoring](performance-monitoring.md) and [validation](validation-07.md).
