FROM ghcr.io/astral-sh/uv:0.13.9 AS uv
FROM python:3.12-slim AS runtime
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock .python-version ./
RUN --mount=type=secret,id=ca,target=/etc/ssl/certs/ca-certificates.crt uv sync --system-certs --locked --no-dev --no-cache
FROM scratch AS agent_sources
COPY intelligence/__init__.py intelligence/
COPY intelligence/agents intelligence/agents
COPY intelligence/tools intelligence/tools
COPY intelligence/providers intelligence/providers
COPY intelligence/core intelligence/core
COPY intelligence/retrieval intelligence/retrieval
FROM runtime AS agent
COPY --from=agent_sources --chmod=755 /intelligence intelligence
USER 10001:10001
ENTRYPOINT [".venv/bin/python", "-B", "-m", "intelligence.agents"]

FROM agent_sources AS graph_sources
COPY intelligence/orchestration intelligence/orchestration
FROM runtime AS coordinator
COPY --from=graph_sources --chmod=755 /intelligence intelligence
USER 10001:10001
ENTRYPOINT [".venv/bin/python", "-B", "-m", "intelligence.orchestration"]

FROM node:24-slim AS web
COPY frontend/ /web/
RUN --mount=type=secret,id=ca cd /web && NODE_EXTRA_CA_CERTS=/run/secrets/ca npm ci --no-audit --no-fund && npm run build

FROM graph_sources AS release
COPY intelligence/api intelligence/api
COPY intelligence/analytics/models.py intelligence/analytics/
COPY intelligence/executive intelligence/executive
COPY intelligence/governance intelligence/governance
COPY intelligence/finance intelligence/finance
COPY intelligence/observability intelligence/observability
COPY --from=web /web/build frontend/build
FROM runtime AS api
COPY --from=release --chmod=755 / /app/
ENV NEXUS_PUBLIC=1 PYTHONDONTWRITEBYTECODE=1
USER 10001:10001
RUN .venv/bin/python -c "from intelligence.api.main import ready; assert isinstance(ready(), dict)"
EXPOSE 8000
CMD [".venv/bin/uvicorn","intelligence.api.main:app","--host","0.0.0.0","--port","8000","--no-access-log","--no-proxy-headers","--limit-concurrency","32","--timeout-keep-alive","5","--timeout-graceful-shutdown","12","--ws","none"]
