# LangGraph coordinator

Start with [the CLI and state diagram](../../docs/orchestration.md). Contracts define coord-1. The supervisor constrains task selection. Engine handles graph nodes and fan-out. Accounting and guard enforce admission and call boundaries. Service and journal own SQLite recovery. Aggregate consolidates validated evidence. Benchmark measures mock execution only.

See [operator recovery](../../docs/recovery.md) before resuming interrupted workflows.
