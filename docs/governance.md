# Enterprise governance for synthetic development

The local control plane registers six operational agents from the instruction registry. Each registration pins the agent version, purpose, technical owner, business department, tools, instruction digest, provider, model and permitted synthetic sources. Policy version 1 assigns review requirements, evaluation standards, budget ceilings and risk tiers. An operator can restrict these capabilities but cannot grant tools outside the existing task registry.

```mermaid
flowchart TB
  subgraph Trusted_local_service
    I[Fixture identity] --> P[Role and policy checks]
    H[Independent reviewer] --> P
    P --> D[(Control state and audit chain)]
    P -->|single use grant| G[Governed dispatcher]
    G -->|recheck each operation| P
    G --> A[Runtime or LangGraph]
    A --> T[Scoped tools and retrieval]
    A -->|allowlisted trace| D
  end
  subgraph Private_offline_review
    E[Independent scorecards] --> M[Analytics and priced ledger]
    M -->|verified signals| P
  end
  T --> S[Read-only development export]
  T --> K[Authorized knowledge]
  A -->|bounded request| X[Simulated model]
  X -->|untrusted structured output| A
```

## Local demonstration

After locked development setup activate .venv. Use a fresh private directory. These examples use trusted synthetic fixtures in one local session. Recreate the [four development histories](validation-06.md#reproduction) first. Set STRESS to the fourth benchmark UUID and STORE to its reviewer directory. The command group below uses Bash.

```bash
STORE=artifacts/reviewer
SCOPE="$STORE/$STRESS/scope"
G=artifacts/governance
gov() { python -m intelligence.governance "$@" --folder "$G"; }
gov init --actor root
for role in invoice reconcile quality support compliance report; do
  gov lifecycle --actor builder --agent "$role" --stage testing
done
gov pricing --actor cost --file docs/synthetic-prices.json
gov assess --actor qa --store "$STORE" --benchmark "$STRESS" --file docs/synthetic-prices.json
gov report --actor audit --csv "$G/report.csv" > "$G/report.json"
gov audit --actor audit > "$G/audit.json"
```

Repeat assess with different UUIDs separately. For longitudinal analysis supply multiple --benchmark arguments in one call only for compatible configurations. The service verifies cards and scoped histories, recomputes analytics monitoring and the financial ledger, then stores evidence IDs, costs and restrictions. Repeated assessment of the same inputs under the same policy is idempotent. Archive prior reports before replacing any input. Assessments are explicitly initiated. No background service runs.

### Run a governed enterprise review

```bash
echo '{"objective":"enterprise"}' > "$G/graph.json"
gov graph --scope "$SCOPE" --actor ops --file "$G/graph.json"
gov report --actor checker
```

Inspect the pending action, budget, task IDs, evidence and policy. Set KEY to the returned request UUID. Only approve after inspection.

```bash
gov review --actor checker --id "$KEY" --choice approve --reason scope_confirmed
gov dispatch --actor ops --scope "$SCOPE" --id "$KEY"
gov report --actor checker
```

An interrupted graph issues a separate checkpoint request bound to the workflow, action digest and original grant scope. Repeat review and dispatch with its new UUID. Reject with --choice reject --reason insufficient_evidence. Dispatching a rejected checkpoint transmits a rejection to LangGraph. Rejected initial execution is never dispatched.

For a single task use `gov request --actor ops --scope "$SCOPE" --file task.json` with a JSON object containing workflow and an existing task_id UUID. When using knowledge, include the same --knowledge index path at request and dispatch. A grant with no review required can be dispatched once by its original requester.

### Policy and lifecycle

A policy update replaces the entire policy and must advance exactly one version. Omitted fields use the initial defaults. Start from the current report's policy to preserve existing restrictions. A restrictive example follows.

```json
{"version":2,"workflows":false,"blocked_tools":["transactions"],"requests":4,"soft_requests":2,"retries":1,"retrieval":false,"minimum":10,"evaluation_days":14,"retain_days":30}
```

Apply with `gov policy --actor steward --file policy.json`. An empty scope_allowlist or index_allowlist denies all corresponding scopes. Null uses the trusted local publisher with existing development and knowledge checks. Empty enabled disables all agents. The gateway accepts the fixed mock model only. It disables assisted planning, rejects nonzero or unbounded graph spending, and enforces request, retry, time, execution and token ceilings. Single-agent requests reserve 1,024 simulated tokens per potential attempt under the existing accounting convention. LangGraph retains its own resource accounting. Soft request exceptions require review. Hard denials cannot be waived.

```mermaid
stateDiagram-v2
  [*] --> draft
  draft --> testing
  testing --> pending
  pending --> approved: independent approval
  pending --> testing: rejection
  approved --> active: steward activation
  active --> suspended
  testing --> suspended
  approved --> suspended
  pending --> suspended
  suspended --> testing: reviewed reactivation
  suspended --> retired
  draft --> retired
  testing --> retired
  pending --> retired
  approved --> retired
```

Use lifecycle with --agent and --stage. A builder requests pending, a reviewer decides the resulting deployment ticket and a steward requests active. Activation and approval both check eligibility. Defaults require five distinct tasks, a 95% pass rate and evidence no older than 30 days. Latest compatible evidence establishes the reviewed dataset, index and coordination mode. Critical gates, unresolved signals, restricted tools, stale evidence and open incidents independently block deployment. Assessment signals remain sticky for this local registry generation. Incident resolution does not erase them. A corrected version needs fresh registration and evidence. Active means eligible for local synthetic use only.

Any configuration revision invalidates outstanding grants across the installation. Expired or superseded grants require fresh requests. A stranded pending deployment can be suspended and independently returned to testing. Changing policy requires reassessment and renewed activation. See [roles](access-control.md), [incident handling](incident-management.md), [monitoring](observability.md) and [limitations](threat-model.md).
