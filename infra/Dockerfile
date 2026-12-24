FROM ghcr.io/astral-sh/uv:0.13.9 AS uv
FROM python:3.12-slim AS runtime
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock .python-version ./
RUN --mount=type=secret,id=ca,target=/etc/ssl/certs/ca-certificates.crt uv sync --system-certs --locked --no-dev
FROM scratch AS agent_sources
COPY intelligence/__init__.py intelligence/
COPY intelligence/agents intelligence/agents
COPY intelligence/tools intelligence/tools
COPY intelligence/providers intelligence/providers
COPY intelligence/core intelligence/core
COPY intelligence/retrieval intelligence/retrieval
FROM runtime AS agent
COPY --from=agent_sources /intelligence intelligence
RUN chmod -R a+rX intelligence
USER 10001:10001
ENTRYPOINT [".venv/bin/python", "-B", "-m", "intelligence.agents"]

FROM agent_sources AS graph_sources
COPY intelligence/orchestration intelligence/orchestration
FROM runtime AS coordinator
COPY --from=graph_sources --chmod=755 /intelligence intelligence
USER 10001:10001
ENTRYPOINT [".venv/bin/python", "-B", "-m", "intelligence.orchestration"]

FROM runtime AS api
COPY intelligence intelligence
RUN chmod -R a+rX intelligence
USER 10001:10001
EXPOSE 8000
CMD [".venv/bin/uvicorn","intelligence.api.main:app","--host","0.0.0.0","--no-access-log"]
