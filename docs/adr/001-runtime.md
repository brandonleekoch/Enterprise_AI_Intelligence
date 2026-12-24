# 001 · Modular Python runtime (accepted)

One local workflow needs reproducible contracts and cheap tests. Keep a single Python 3.12 project with uv.lock, Pydantic and FastAPI. A synchronous provider protocol isolates vendor formats without SDKs. Docker installs only runtime dependencies. Run modules from the repository root. This avoids service coordination but provides no process isolation.

Add LangGraph when resumable execution is needed. Prefer PostgreSQL transactions and pgvector for evidence and retrieval under shared access controls. Introduce Redis only for disposable state. Revisit the synchronous interface before concurrent inference. Keep React and TypeScript separate from backend dependencies and use OpenTelemetry for portable instrumentation.
