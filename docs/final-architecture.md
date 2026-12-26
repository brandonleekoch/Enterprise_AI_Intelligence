# Nexus architecture

```mermaid
flowchart LR
  Lab[Private syn-1 publisher] --> Scope[Partition export]
  Scope --> Worker[Six agents and LangGraph]
  KB[Role and date filtered kb-1] --> Worker
  Worker --> Events[Execution and review journals]
  Events --> Reviewer[Independent OPS-1 checks]
  Lab -->|private truth| Reviewer
  Reviewer --> History[Reviewer history]
  History --> Stats[Connected groups and monitoring]
  History --> Ledger[Cost and value ledger]
  Stats --> Policy[Governance and incidents]
  Ledger --> Policy
  Policy --> Catalog[Executive evidence catalog]
  Catalog -->|manual disclosure review| Snapshot[Pinned synthetic release]
  Snapshot --> API[Read-only FastAPI and mock assistant]
  API <--> React[Same-origin React Command Center]
```

## Private review path

1. [Contracts](architecture.md) separate execution, assessment and authority. [Synthetic data](synthetic.md) uses distinct case families and operational projections.
2. [Agent tools](agents.md) scope reads to a task. [LangGraph](orchestration.md) records dependencies, checkpoints and review decisions. [Retrieval](knowledge.md) filters by role and effective date.
3. [Independent review](evaluation.md) replays evidence and arithmetic and checks workflow dependencies. Worker output is complete before the reviewer joins labels. Scores never become operational prompts. Shared-host validation assumes trusted code. For hostile code require separately administered isolated workers with read-only exports and no outbound network.
4. [Analytics](analytics.md) groups related observations. [Finance](financial-intelligence.md) distinguishes reviewed and productive output. [Governance](governance.md) gates approvals independently of return. [Observability](observability.md) separates execution health from quality.
5. [Executive planning](executive-agent.md) selects closed queries. Renderers bind claims to approved cells. No model can grant itself authority.

## Public path

[Dashboard](dashboard.md) hash navigation stays on the root document. The server mounts compiled files only after API routes. The release comprises demo.json and its digest. Every readiness probe reparses and validates the file, including the publication-time freshness relationship. The presentation cache, 32-entry scenario cache and rate counter are process-local. A restart clears them. Public projections carry historical results, illustrative monitoring and modeled costs. The only current signal shown is demo API readiness.

The build copies selected application modules, fonts and static files. No generation, evaluation, tests, reviewer history, knowledge index, labels, private volumes, model key or external database is needed. The private platform and demonstration share contracts and calculations. There is no return path from a browser to the operational system.
