# Durable orchestration and recovery

## Storage and replay

Use local Linux storage with POSIX locks and SQLite support. Each workflow UUID owns a private directory, an advisory writer lock, graph.sqlite for the LangGraph SQLite saver and ledger.sqlite for the initial request, effects and correlated events. Thread ID equals workflow UUID. The checkpoint payload contains identifiers, typed decisions and reservations. Runtime objects, credentials and network handles are never serialized. Mount history separately from source data. Preserve the whole workflow directory including any SQLite sidecars when making a quiescent backup.

```mermaid
sequenceDiagram
    participant C as Coordinator
    participant G as SQLite checkpointer
    participant J as Effect journal
    participant W as Scoped worker
    C->>G: Commit reservations synchronously
    C->>J: Claim workflow and task effect
    C->>W: Dispatch once within retry allowance
    W->>J: Commit validated Run and SHA-256
    W->>G: Submit completed slot
    C->>J: Read and verify all wave outcomes
    C->>G: Checkpoint progress and next transition
```

Each graph superstep uses synchronous persistence. A single local coordinator owns the file lock. SQLite enforces unique effect keys per workflow. Workers use independent connections and short commits. Scheduling decisions are not a second source of results. The graph references the child Run as stored in the journal. Inspect a child through the CLI. The optional planner has its own effect key.

## Operator procedure

1. Use `flow history` to recover the UUID after an interrupted terminal. Use `flow inspect UUID` and `flow events UUID`. Inspect the checkpoint ID, next nodes, reservations, progress and outstanding review. A writer lock conflict means another local process is active.
2. Use `flow resume UUID` with the unchanged export. A new process revalidates the request, scope, plan and stage, then continues from the saved frontier. An outstanding human interrupt needs a bound review decision. Resuming a terminal workflow returns its existing result.
3. A committed child effect with a missing graph update is reconciled by key and digest. A claimed effect without a durable response is uncertain. Recovery retains other results, records the unsettled allocation and stops for review. A missing planner receipt fails closed. Inspect provider-side usage separately before considering a new explicitly authorized workflow. Never delete an intent to force replay.
4. If a checkpoint, artifact or authorization check fails, stop. Preserve the affected history and restore only a trusted complete backup. Do not load checkpoint databases from unknown sources. A lost or rolled-back database can defeat idempotency. Reconcile external effects before any replacement execution.

External calls and local transactions cannot commit atomically. A crash just before an external call may also look uncertain. This design prefers a skipped task over unapproved repeat spend. It provides single-writer recovery and idempotent recorded effects within the retained history. It offers no distributed lease, exactly-once external billing, remote backups or tamper resistance.

Cancellation uses a local marker checked before dispatch and at boundaries. A running worker can finish before cancellation takes effect. Review rejection terminates the workflow without approving outside actions. An acknowledgement of an exhausted budget never increases its limits.

## Events

Local structured events include workflow UUID, sequence, UTC timestamp, graph transitions, checkpoint identifiers, allocations, case and task, child UUID, provider mode, usage, latency, failure and retry categories, handoffs, interrupts and decision binding. Review reasons are retained in the private decision record. Use short non-sensitive operator text. Events may repeat around crash recovery. The effect journal is authoritative for child outcomes. External tracing is disabled during coordinator operation. These are correlation fields for future telemetry integration. No exporter is configured.
