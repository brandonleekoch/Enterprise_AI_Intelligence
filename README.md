# Nexus · Enterprise AI Command Center

**Enterprise_AI_Intelligence** connects AI operations with independent quality checks, financial modeling and governance. Explore six operational agents and recorded LangGraph workflows through eight interactive views. Every benchmark uses synthetic data and simulated inference.

![Nexus desktop command center](docs/screens/home.png)

## Start the dashboard

Use uv, Python 3.12, Node 24 and npm 11. Run in the repository root.

```bash
uv sync --locked
uv run --locked python -m intelligence.api.snapshot
npm --prefix frontend ci
uv run --locked uvicorn intelligence.api.main:app --host 127.0.0.1 --port 8031 --no-access-log
```

In a second terminal run `npm --prefix frontend run dev` and visit [the local command center](http://127.0.0.1:5173). No credentials, private histories or live models are needed.

Select Compliance to investigate a critical failure despite full execution success. Inspect the affected workflow, compare baseline and RAG, recalculate downside scenarios and ask the executive assistant what prevents deployment. Use Export to download scoped Markdown, CSV and JSON.

| Analytics | Scenario simulator | Governance |
|---|---|---|
|![Analytics](docs/screens/analytics.png)|![Finance](docs/screens/finance.png)|![Governance](docs/screens/governance.png)|

[All desktop and mobile screenshots](docs/dashboard.md) · [Architecture](docs/frontend-architecture.md) · [Demo security and reproduction](docs/demo-mode.md) · [Validation](docs/validation-11.md)

React, TypeScript, Vite and D3 render the interface. FastAPI serves a checksum-validated historical release and runs the existing Decimal scenario engine and governed executive service. Public queries have read-only synthetic scope. The demonstration provides no production authentication, live telemetry or proof of realized savings. See the validation report for resource constraints.

## Previous milestones

**Milestone 10** adds [executive questions and briefings](docs/executive-agent.md) over approved synthetic reports. See the [query catalog](docs/executive-query-catalog.md), [export contracts](docs/executive-reporting.md) and [development results](docs/validation-10.md).

**Milestone 9** adds a [local governance gateway](docs/governance.md), independent deployment gates, scoped reviews, incident history and [operational monitoring](docs/observability.md). See the [validation report](docs/validation-09.md).

**Milestone 8** adds [cost attribution and financial modeling](docs/financial-intelligence.md). Run `python -m intelligence.finance scenarios` after development setup. See [observed usage and illustrative economics](docs/validation-08.md).

**Milestone 7** adds [offline statistical analytics](docs/analytics.md) for synthetic evaluation histories. See the [measured comparisons and monitoring demonstration](docs/validation-07.md). Run `python -m intelligence.analytics scenario` after development setup.

**Milestone 6** adds independent OPS-1 scorecards for six read-only agents and their LangGraph workflows, including retrieval evidence checks and separate qualitative review. The default mock runs without credentials. Optional Ollama and OpenAI adapters require explicit opt-in. All measured results use synthetic data.

## Run the standalone Python demo

Install [uv](https://docs.astral.sh/uv/) 0.13.9 and Git. Run from the repository root in Bash. uv selects Python 3.12 and can download it if missing.

```bash
uv sync --locked
uv run --locked python -m intelligence.agents.demo > execution.json
cat execution.json
uv run --locked uvicorn intelligence.api.main:app --no-access-log
```

From another terminal, run `curl -fsS localhost:8000/health` and `curl -fsS localhost:8000/ready`. Expect status values `ok` and `ready`. Readiness means the application loaded valid configuration and uses the built-in mock. No downstream service is probed. The API exposes only probes and FastAPI documentation. Keep it on loopback.

Export `EAI_LOG_LEVEL` as INFO (default), WARNING or ERROR before starting. The example file is a template only. Probe logs emit JSON on stderr at INFO. Uvicorn maintains its own server logs.

### Synthetic lab

After syncing, run from the repository root. Choose a new destination for each run.

```bash
run=data/generated/example
uv run --locked python -m intelligence.synthetic generate "$run" --profile smoke --seed 42
uv run --locked python -m intelligence.synthetic validate "$run"
uv run --locked python -m intelligence.synthetic report "$run"
```

Use [the runbook](docs/synthetic.md) for scale, assumptions, configuration and replay commands. See the [data dictionary](docs/dictionary.md), [workflow and benchmark specifications](docs/benchmarks.md), [architecture decision](docs/adr/003-synthetic.md), [development analysis](docs/analysis.md) and [validation record](docs/validation-02.md). Keep the dataset root private. Only mount a scoped operational export for a downstream consumer.

### Operational agents

After the smoke lab above, publish a development-only input folder and run a small batch.

```bash
uv run --locked python -m intelligence.synthetic.publish "$run" data/generated/agent-inputs
uv run --locked python -m intelligence.agents list
uv run --locked python -m intelligence.agents batch data/generated/agent-inputs invoice --limit 2
```

See [the six-agent walkthrough](docs/agents.md), [tool contracts](intelligence/tools/README.md), [isolated Docker execution](docs/security.md), [design decision](docs/adr/004-agent-runtime.md) and [validation report](docs/validation-03.md). The provider recommends follow-up actions. Calculations and citations come from the trusted runtime. Mock outcomes do not measure model accuracy.

### Multi-agent workflows

Reuse the development export from the agent example above.

```bash
uv run --locked python -m intelligence.orchestration list
uv run --locked python -m intelligence.orchestration --scope data/generated/agent-inputs plan enterprise
uv run --locked python -m intelligence.orchestration --scope data/generated/agent-inputs run enterprise --concurrency 3
```

Inspect the returned status and review proposal before continuing. See the [walkthrough and graph](docs/orchestration.md), [checkpoint recovery](docs/recovery.md), [security boundary](docs/security.md), [architecture decision](docs/adr/005-orchestration.md) and [benchmark report](docs/validation-04.md).

### Enterprise knowledge

Reuse the published inputs above. Generate into a fresh ignored artifacts/corpus folder.

```bash
uv run --locked python -m intelligence.retrieval generate
uv run --locked python -m intelligence.retrieval index
uv run --locked python -m intelligence.retrieval search invoice BUY-7
uv run --locked python -m intelligence.agents --knowledge artifacts/kb.sqlite batch data/generated/agent-inputs invoice --limit 1 --emit-records
uv run --locked python -m intelligence.orchestration --scope data/generated/agent-inputs --knowledge artifacts/kb.sqlite run enterprise
```

See the [knowledge guide](docs/knowledge.md), [retrieval measurements](docs/validation-05.md) and [architecture decision](docs/adr/006-knowledge.md). The default index uses deterministic hash vectors. See the independent reviewer below for execution scoring.

### Independent evaluation

Reuse the synthetic lab above. Run the credential-free development benchmark and inspect the IDs of assessments and reports.

```bash
uv run --locked python -m intelligence.evaluation benchmark "$run"
uv run --locked python -m intelligence.evaluation benchmark "$run" --index artifacts/kb.sqlite --coordinated --simulate-review
uv run --locked python -m intelligence.evaluation history
```

The second command uses simulated read-only review continuations. See the [walkthrough](docs/evaluation.md), [rubric and metrics](docs/evaluation-rubrics.md), [validation report](docs/validation-06.md) and [decision](docs/adr/007-review.md).

### Docker alternative

```bash
docker build -f infra/Dockerfile -t enterprise-ai:m1 .
docker run --rm -p 127.0.0.1:8000:8000 enterprise-ai:m1
docker run --rm enterprise-ai:m1 .venv/bin/python -m intelligence.agents.demo
```

Behind a TLS proxy, add `--secret id=ca,src=/etc/ssl/certs/ca-certificates.crt` to the build using a trusted host CA bundle. BuildKit mounts it for dependency installation only.

### Validation

Run `bash infra/check.sh` from a clean checkout. It synchronizes the lock, checks Ruff lint and format, runs strict mypy and pytest, scans tracked working files with detect-secrets and audits installed packages against PyPI. Stage new files before scanning. The audit sends package names and versions and requires internet access. To lint workflow syntax separately run `uvx --from actionlint-py actionlint`.

## Repository map

Under `intelligence/`, core owns settings and shared records, providers owns model I/O, agents owns the operational runtime and demo, evaluation owns independent assessment and benchmark reports, api serves probes and observability emits events. Synthetic generation and review logic live in `synthetic/`. Task-bound tools live in `tools/`. The LangGraph runtime lives in `orchestration/`. The local knowledge index and citation pipeline live in `retrieval/`. Offline retrieval judgments stay in `evaluation/`. Analytics consumes private review history in `analytics/`. Finance models synthetic economics. Governance controls admission through a separate trusted gateway. The React dashboard lives in `frontend/src/`. Tests live in `tests/`, build and check scripts in `infra/`, CI in `.github/workflows/`.

Read [architecture and contracts](docs/architecture.md), [evaluation](docs/evaluation.md), [security and governance](docs/security.md) and decisions on [runtime](docs/adr/001-runtime.md) and [evaluation independence](docs/adr/002-evaluation.md).

## Roadmap

1. Enterprise architecture and foundation
2. Synthetic enterprise data and operational workflows
3. Specialized operational agents
4. Multi-agent orchestration
5. Enterprise knowledge management and RAG
6. Independent AI evaluation engine (current)
7. Statistical performance analytics
8. Cost optimization and business impact modeling
9. AI governance, security and observability
10. Executive intelligence agent
11. Full-stack enterprise dashboard
12. Final validation, documentation and public deployment
