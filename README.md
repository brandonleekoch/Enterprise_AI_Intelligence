# Nexus · Enterprise AI Intelligence

## [Launch the live Command Center ↗](https://nexus-synthetic-demo.onrender.com)

No sign-in required. Explore eight views using synthetic data and simulated inference. If Render has put the service to sleep, the first load may take a moment.

**Which AI agents can an organization trust, and what value do they deliver after review?** Nexus connects operational evidence, independent evaluation, cost modeling and deployment decisions in one Command Center.

[All 12 milestones complete](docs/release-notes-v1.0.0.md) · [Deployment validation](docs/validation-12.md#public-deployment) · [Seven-minute demo](docs/demo-walkthrough.md) · [Desktop and mobile gallery](docs/dashboard.md) · [Architecture](docs/final-architecture.md) · [Validation](docs/validation-12.md) · [Deployment](docs/deployment.md)

![Nexus Command Center with six operational agents and a critical compliance alert](docs/screens/home.png)

## Follow a failure through the business

In the historical stress sample, all 60 agent executions completed. One compliance decision missed an unauthorized approval when the receipt was missing. The independent reviewer scored it **45/100**. The parent workflow scored **55/100**. A six-task fallback reduced productive credit to **54 tasks**. Governance blocked deployment despite successful execution.

Open **Compliance** in the radial network, inspect the affected workflow and explore the cost of fallback. Change monthly volume in Financial Intelligence, then ask “What is preventing compliance deployment?” Inspect the cited measures and export a briefing.

The demonstration preserves the original failure. The corrected candidate passed the development replay and still requires governance review. All data is synthetic. All inference is simulated. Financial projections are conditional estimates.

|Independent analytics|Financial scenarios|Governance and risk|
|---|---|---|
|![Connected performance measures](docs/screens/analytics.png)|![ROI and payback controls](docs/screens/finance.png)|![Deployment restrictions](docs/screens/governance.png)|

## Run the credential-free demo

From the repository root with Docker BuildKit installed, run

```bash
docker build -f infra/Dockerfile -t nexus-demo:12 .
docker run --rm --read-only --cap-drop ALL --security-opt no-new-privileges -p 127.0.0.1:8000:8000 nexus-demo:12
```

Open [the local Command Center](http://127.0.0.1:8000/). No database, reviewer history, external model, API key or sign-in is required. The local build uses the same pinned demonstration snapshot as the release candidate.

For development use Python 3.12, uv, Node 24 and npm 11.

```bash
uv sync --locked
npm --prefix frontend ci
npm --prefix frontend run build
uv run --locked uvicorn intelligence.api.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

For hot reload use the [two-server development setup](docs/demo-mode.md). Run [the full checks](docs/validation-12.md#reproduction) before proposing changes.

## How it works

|Layer|Responsibility|
|---|---|
|Synthetic enterprise|DuckDB and Parquet generate separate case families, task projections and private reviewer truth.|
|Six operational agents|Invoice validation, financial reconciliation, customer support, data quality, compliance and operational reporting use scoped read-only tools.|
|Orchestration and knowledge|LangGraph coordinates dependencies, checkpoints and review pauses. SQLite retrieval filters versioned publications by role and date.|
|Independent assessment|A separate reviewer verifies evidence, policy, arithmetic and parent outcomes against frozen records. Operational agents receive no assessment answers.|
|Statistics and finance|Connected groups, paired comparisons and monitoring expose uncertainty and deterioration. Decimal models translate productive work into cost, NPV, ROI and payback scenarios.|
|Governance and executive intelligence|Lifecycle controls and incidents constrain deployment. Closed queries generate recommendations with inspectable evidence.|
|Command Center|React, TypeScript, D3 and Vite deliver eight views. FastAPI and Pydantic serve a pinned aggregate snapshot and bounded same-origin requests.|

## What was measured

- The enterprise lab generated 100,000 customers, 500,000 operational tasks and one million transactions in 21.8 seconds. The knowledge index covered 10,000 publications.
- The evaluation used three ranked cases per role per partition, with matched standalone and coordinated execution. [Benchmark results](docs/benchmark-results.md) separate development, validation, adversarial and held-out samples.
- The mock executive replay matched 22 expected dispositions. Browser tests exercised desktop and mobile layouts against the compiled production image.
- A modeled 36-month base scenario yields 62.85% loaded ROI and payback in month 13. The conservative scenario never reaches payback. [Financial assumptions](docs/roi-scenario-analysis.md) determine the difference.

The samples are small, the retrieval vectors are synthetic and no live model or operating savings were measured. The demonstration cannot authorize operational changes. Review [security controls](docs/production-readiness.md), [limitations and licensing](docs/known-limitations.md) and the [change history](CHANGELOG.md).
