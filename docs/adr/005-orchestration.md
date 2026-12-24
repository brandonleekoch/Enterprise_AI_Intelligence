# 005 · Bounded LangGraph coordination (accepted)

Use a LangGraph StateGraph with explicit conditional routing, parallel Send nodes, barrier reconciliation and interrupt/resume. The persisted workflow format is coord-1. The supervisor binds existing development tasks and only links same-case prerequisites. Finite topological ordering templates constrain model-assisted routing. The published case structure does not support a fictional six-task case. Cross-case results therefore remain separate.

The SQLite checkpointer provides a local persisted frontier. A second ledger closes the gap between durable agent results and graph commits. A missing response after a recorded intent suppresses automatic re-execution. This costs storage and can conservatively leave an unexecuted assignment unresolved. Advisory locks limit this design to a trusted local coordinator.

Reuse agent-run-1 and the earlier v1 wire contracts unchanged. No database migration is needed for prior agent history. LangGraph and its SQLite saver are locked in uv.lock. A separate Docker target includes only operational code and coordination. The worker threads share a process but each owns its adapter and scoped data connection. A process per worker or a distributed queue would require a new trust and recovery design.
