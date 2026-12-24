FROM ghcr.io/astral-sh/uv:0.13.9 AS uv
FROM python:3.12-slim
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock .python-version ./
RUN --mount=type=secret,id=ca,target=/etc/ssl/certs/ca-certificates.crt uv sync --system-certs --locked --no-dev
COPY intelligence intelligence
RUN chmod -R a+rX intelligence
USER 10001:10001
EXPOSE 8000
CMD [".venv/bin/uvicorn","intelligence.api.main:app","--host","0.0.0.0","--no-access-log"]
