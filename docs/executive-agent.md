# Executive intelligence

The executive service answers questions from approved synthetic aggregates. A reviewer controls publication. The board can ask about results without obtaining benchmark answers, raw executions, task IDs, individual reviews or a price book.

```mermaid
flowchart LR
  subgraph Reviewer
    E[Development scorecards] --> A[Analytics and matched comparisons]
    E --> F[Finance ledger and scenarios]
    A --> P[QA publication]
    F --> P
    P --> G[Governance store and audit chain]
    G --> D[Authorized projection and current restrictions]
  end
  subgraph Session
    Q[Query and filters] --> I[Intent and fixed plan]
    D --> T[Aggregate tools]
    I --> T
    T --> C[Claims and advisory rules]
    C --> V[Recompute selection and check citations]
    V --> R[JSON or Markdown]
  end
  I <--> M[Bounded provider choices]
  C <--> M
  V --> G
```

## Publish a development catalog

Use Python 3.12 with `uv sync --locked` and activate .venv. Follow [development reproduction](validation-06.md#reproduction). Assign the four new benchmark UUIDs to BASE, RAG, GRAPH and STRESS in execution order. Run the [governance demonstration](governance.md#local-demonstration) in the same Bash session through stress assessment, retaining G, STORE and the gov helper. Then run as the trusted local reviewer.

```bash
for id in "$BASE" "$RAG" "$GRAPH"; do
  gov assess --actor qa --store "$STORE" --benchmark "$id" --file docs/synthetic-prices.json
done
python -m intelligence.governance.publication --folder "$G" --store "$STORE" \
  --prices docs/synthetic-prices.json --baseline "$BASE" --rag "$RAG" \
  --coordinated "$GRAPH" --stress "$STRESS"
python -m intelligence.evaluation.executive --folder "$G"
```

Each publication replaces the available catalog. A subset is allowed. Assess each cohort separately. Publication verifies configuration shape, simulated model, unique agent tasks, one workflow objective, pricing digest, evaluation membership, critical gates and economic reconciliation. The reviewer designates the coordinated no-index stress sample. Only development samples with 3–120 children qualify. Per-role and parent summaries require at least three records. Small counts remain sensitive. The independent question suite expects all four specific development populations.

## Application boundary

Construct one `Session(Desk(control, principal))` per trusted principal and conversation. Call `ask(Query(...))` for an Answer. The local CLI binds the board fixture. A future authenticated host must derive the principal server-side, protect the SQLite service and its files, disable client control over providers and directories and enforce tenant isolation. No privileged HTTP route exists. Authorization failures raise PermissionError. The CLI masks validation and storage errors. A denied question returns no facts. Policy or pricing changes require republication. A concurrent state change prevents release. A catalog or selected source older than 30 days requires fresh evidence. Publication cannot refresh old evaluations.

The phrase grammar and first-option mock run without network access. A model can choose an intent from an enum mapped to a fixed tool set, then an advisory category from approved possibilities. Known requests must agree with the deterministic route. No generated prose or numeric field enters the answer. For local Ollama use `--provider ollama --model-id MODEL --live` after registering `ollama/MODEL` in executive_models through a new steward policy version and republishing. OpenAI uses the corresponding openai prefix and OPENAI_API_KEY. Require exact returned model identity. A provider gets the synthetic question and later a bounded list of indicator names and priority. Only send sanitized synthetic questions. Live language understanding and provider availability remain unverified.

Limits default to four successful turns, 512 characters per question, seven tools, 15 seconds and 4,096 tokens. At most two provider calls per answer with 128 generated tokens each, zero retries and conservative preflight byte estimates. Provider framing and actual metering may differ. Deadlines check elapsed time at boundaries and cannot preempt blocked local storage. Correlation IDs, tool names, outcomes, timing and token counts enter governance audit history. No conversation transcript is retained by the service.

See the [query catalog](executive-query-catalog.md), [reporting contract](executive-reporting.md) and [validation](validation-10.md).
