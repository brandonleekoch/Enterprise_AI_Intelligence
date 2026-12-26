# Architecture and contract guide

## Current local execution

```mermaid
flowchart LR
  subgraph Local["Local process boundary"]
    CLI --> Demo --> Mock
    Mock --> Schema[JSON Schema validation]
    Schema --> Record[Execution v1]
    API[FastAPI probes] --> Logs[JSON events]
  end
  Record --> Stdout[Inspectable JSON]
  Operator --> API
```

## Target architecture (deferred)

```mermaid
flowchart TB
  subgraph Client["Untrusted client"]
    UI[React and TypeScript]
  end
  subgraph Execution["Operational identity"]
    API[FastAPI] --> Graph[LangGraph]
    Graph --> Agent --> Gateway[Policy and approval gate]
    Graph --> Redis[Redis transient jobs and cache]
    Agent --> Retrieval --> Vector[pgvector]
    Agent --> Runs[(PostgreSQL run evidence)]
  end
  UI --> API
  Gateway --> External[External tools and model providers]
  External --> Validation[Validate untrusted responses] --> Agent
  subgraph Review["Independent review identity"]
    Gold[Restricted benchmark] --> Evaluator
    Evaluator --> Scores[(Versioned assessments)]
  end
  Runs -->|read only| Evaluator
  subgraph Reporting["Read-only reporting"]
    Scores --> Analytics
    Runs --> Analytics
    Outcomes[Verified business outcomes] --> Analytics
    Analytics --> Executive[Executive summaries with citations]
  end
  Executive --> UI
  Graph --> Filter[Redact and minimize]
  Evaluator --> Filter
  Filter --> OTel[OpenTelemetry] --> Tracing[Langfuse-compatible traces]
```

PostgreSQL will own durable state and vector references. Redis loss must permit replay from durable records with idempotency keys. LangGraph will checkpoint pending approvals and bound retries. Telemetry will correlate run IDs and model spans without storing raw content. No component in this diagram constitutes a deployed service.

## Wire rules

Use Pydantic model_validate_json and model_dump_json. Unknown fields and unsupported schema versions fail validation. Missing schema_version defaults to "1". Introduce new versions with explicit readers and migration tests before changing persisted semantics.

- Task identifies an instruction. Execution binds a run UUID to the task, versioned agent, provider/model, usage, tool attempts and evidence. Exactly one payload is present. Succeeded requires output, failed requires a classified error, awaiting_approval requires action and reviewer role. Pending grants no authority.
- ToolCall records tool identity, outcome and SHA-256 of argument bytes. AuditEvent records run, actor, action and timezone-aware timestamp. Neither implies a durable audit store.
- Provider.generate accepts a prompt and developer-controlled, valid, self-contained JSON Schema (2020-12). Never accept user schemas or external references. Adapters must validate structured output and translate failures into ProviderError with category and retryability. Future OpenAI, Anthropic, Azure OpenAI and Ollama adapters will map native model/deployment names, token counts, elapsed milliseconds and estimated millionths of USD into common fields.
- The demo reuses fixture UUIDs for deterministic snapshots. It counts whitespace-separated words as tokens and sets simulated latency and cost to zero. Verify the evidence by hashing the UTF-8 instruction without a trailing newline. The URI points inside the same record. This integrity check cannot authenticate the producer. Production runs will need unique IDs and immutable storage.

## Current offline enterprise lab

```mermaid
flowchart LR
  subgraph Trusted["Trusted local build and validation"]
    Config[Seed and configuration] --> Generator[DuckDB generator]
    Generator --> Input[Operational Parquet]
    Generator --> Ledger[Injection ledger]
    Input --> Reference[SQL decisions]
    Input --> Truth[Independent joins and Python adjudication]
    Input --> Split[Family partitions]
    Input --> Checks[Integrity and agreement checks]
    Ledger --> Checks
    Reference --> Checks
    Truth --> Checks
    Split --> Checks
    Checks --> Report[Aggregate Markdown report]
  end
  Split --> Export[Scoped operational export]
  Export --> Consumer[Future isolated read-only consumer]
```

The lab is invoked by CLI separately from FastAPI. See [access boundaries](benchmarks.md) before using a partition.

## Current operational execution

The [single-agent runtime](agents.md) consumes a minimal, development-only derivative of the scoped export. The [tool registry](../intelligence/tools/README.md) mediates evidence reads. Model adapters select a bounded recommendation under a task-specific schema. The operational history contains no verification scores. These components run separately from the original probe application and echo demo. Remote and local adapters were tested with fixtures only.

## Local multi-agent coordinator

See the [LangGraph state diagram and scenario specifications](orchestration.md), [effect and checkpoint sequence](recovery.md) and [coordination ADR](adr/005-orchestration.md). The coordinator wraps the existing agent runtime and is separate from the API, publisher and independent evaluation contracts.

## Knowledge publication and use

The [knowledge architecture and sequence diagrams](knowledge.md) show the separate publisher, read-only task retrieval, model boundary and offline IR benchmark. Supplying a snapshot enables an additional constrained interpretation and excerpt on the existing provider request. The default agent path remains available without an index. See [ADR 006](adr/006-knowledge.md).

## Independent performance review

The [review architecture](evaluation.md) adds a trusted publisher, separate operational worker, private deterministic evaluation and optional qualitative review. The evaluator reads frozen agent runs or workflow snapshots plus child ledgers. Results live in reviewer-owned SQLite. The [rubric](evaluation-rubrics.md) distinguishes operational completion, evidence resolution and correctness. [ADR 007](adr/007-review.md) describes the boundary. The FastAPI surface is unchanged.

## Offline performance intelligence

[Analytics](analytics.md) reads independent review artifacts across a one-way trust boundary. The operational graph has no dependency on reports or alert decisions. [ADR 008](adr/008-analytics.md) records the statistical unit and storage choices.

## Reviewer financial analysis

[Finance](financial-intelligence.md) consumes verified development observations and synthetic manual histories. The analytical reader optionally returns cost inputs from the same validated artifacts. Worker contracts and dependency sets stay unchanged. Parent totals serve as cross-checks, while leaf rows carry costs. [ADR 009](adr/009-finance.md) describes this boundary.

## Central oversight

[ADR 010](adr/010-governance.md) adds a [trusted gateway](governance.md). It passes a narrow callback to the existing runtime and graph workers. The local managed runner executes trusted Python code in-process. Its callback never enters serialized LangGraph state, model prompts or tool arguments. The separate restricted worker images do not include the control plane. Reviewer-side telemetry joins use existing run and workflow identities. The governed route accepts only development data and simulated inference.

## Executive projection

[ADR 011](adr/011-executive.md) separates reviewer-side publication from board queries. The [executive service](executive-agent.md) reads approved aggregates and a current governance projection. It rechecks authority on release. Independent question checks live with the evaluators. Operational workers have no call path into this service.

## Enterprise AI Command Center

The [dashboard architecture](frontend-architecture.md) joins the historical aggregate release, executive session, finance engine and eight interactive views. [Demo preparation](demo-mode.md) runs without reviewer access.
