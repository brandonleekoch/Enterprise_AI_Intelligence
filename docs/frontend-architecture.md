# Frontend and service architecture

```mermaid
flowchart LR
  subgraph Reviewer
    R[Reviewed synthetic development histories] --> P[Governance publication]
    P --> S[Sanitized release and checksum]
  end
  subgraph Demo
    S --> A[FastAPI v1]
    A --> D[Snapshot desk]
    D --> E[Executive session and verified claims]
    A --> F[Decimal scenario engine]
    A --> X[Typed exports]
    U[React and TypeScript] <-->|Same origin| A
    U --> V[D3 hierarchy and shape]
  end
```

Vite bundles local Inter fonts and Lucide icons. A hash route selects each page and agent detail. CSS variables provide dark and light palettes. D3 hierarchy computes radial positions, SVG draws links, and native buttons provide keyboard selection. D3 shape renders sampled curves with pointer and range controls. Reduced motion removes transitions. The workflow view shows only the recorded edges. Charts format observations and map them to pixels. No financial formulas or inference tests run in React.

## Public contract

All paths below are relative to /api/v1. The existing /health and /ready probes remain available. The browser loads the approved overview once. A page refresh reloads that same release.

|Method and path|Input|Result|
|---|---|---|
|GET /overview|None|Four samples, catalog, monitored service window, comparison and illustrative series|
|GET /agents, /agents/{role}|cohort|Group map including portfolio, or an approved role profile|
|GET /workflows|cohort|Recorded graph list with public run label, steps, outcomes and costs|
|GET /performance, /finance|cohort|Approved analytical cells or finance subset|
|GET /governance, /health, /evidence|None|Registry aggregates, historical telemetry or source directory|
|POST /scenarios|Bounded simulator inputs, default {}|Nominal monthly and annual results, three cases, sensitivities|
|POST /questions|Query plus optional prior validated scope and turn 0–3|Executive-1 result plus ordered cell references|
|POST /exports|Report, format, cohort and applicable filters or simulator inputs|Attachment from fresh governed execution|

Cohort identifiers are baseline, rag, coordinated and stress. An empty graph list denotes standalone tasks. The service rejects unsupported roles, provider parameters and extra body fields. Correlation IDs accompany API responses. Unknown configurations, insufficient evidence and execution failure remain distinct. Browser state holds up to four exchanges. The stateless API accepts one previous filter object and never treats that object as authority. Reset clears local history. Explicit comparisons and scenario questions use their prescribed scopes.

The public projection replaces internal report IDs with configuration names at publication and derives stable references from the release checksum. The desk fixes authorization, model and time for immutable replay. The normal reviewer desk keeps its current clock, policy checks and independent audit history.
