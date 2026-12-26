# Milestone 12 · Final validation and public deployment

## Baseline and freeze

Reviewed main at 782564c. [Architecture](architecture.md), the [synthetic validation](validation-02.md), [agents](validation-03.md), [LangGraph](validation-04.md), [knowledge](validation-05.md), [evaluation](validation-06.md), [analytics](validation-07.md), [finance](validation-08.md), [governance](validation-09.md), [executive intelligence](validation-10.md) and [Command Center](validation-11.md) remain available. The snapshot and historical assessment narrative are unchanged.

The original development stress run reproduced 59/60 children and 9/10 workflows. The agent emitted both findings but treated missing documentation as uncertainty about authorization. Compliance v1.1 retains both findings and escalates the confirmed violation. Register conflicts still take priority. The regression uses the original task UUID in tests/test_evaluation.py. Replaying the incorrect disposition scores 45. The corrected case scores 100. The original 55-point parent and approval block remain visible.

The first suite after correction had 210 passes and three failures. Finance, governance and executive tests required an actual failed child to exercise their gates. A mock-only development fixture in tests/historical.py now reproduces the old disposition before scoring, without changing expected gate outcomes or providing labels to agents. The corrected ten-round run passed 60/60 and 10/10. No deployment state changed.

The evaluation freeze is 29519d0. The supplemental hybrid retrieval protocol was committed at 0a83286 before reserved search execution. Later dictionary formatting changes are cosmetic. The enterprise controller starts subprocesses with sanitized environments and task-scoped inputs. It closes the run before joining reviewer labels. The reviewer never supplies expected output to workers. Shared filesystem access is a limitation. No held-out tuning or live model calls occurred.

## Verification record

|Check|Local result|
|---|---|
|uv locked sync, Ruff lint and format, strict mypy|Passed, 103 typed files|
|pytest|214 passed in 106.39 seconds|
|Tracked secret scan and pip-audit|Passed, no known vulnerabilities reported|
|npm ci, ESLint, TypeScript and production Vite build|Passed. Two Lucide client-only directive warnings were reviewed and filtered narrowly for the client build. No remaining build warnings.|
|npm audit and actionlint|Zero known vulnerabilities reported and workflow lint passed|
|Production Docker and Playwright|Five passed in 34.8 seconds on Chromium. No console errors in desktop or mobile tours. Graceful Uvicorn shutdown observed.|
|Offline edge test|Expected HTTPS origin served with HSTS, wrong host 400, foreign scheme 403. No internet connection required.|
|Post-merge CI and external smoke|Passed. See the [public deployment record](#public-deployment) for evidence and scope.|

The initial build required a trusted CA mount. Full runtime copies exhausted VFS space. Consolidating the release stage and clearing generated build caches enabled startup. The initial restricted shell stalled in async tests. The completed suite ran with socket and package registry access. Browser checks covered 1440 × 1024 and 390 × 844, keyboard selection, theme, seven radial widths, workflow gate, charts, finance recalculation, evidence, assistant refusal, JSON and Markdown downloads, HTTP restrictions and readiness. [Gallery](dashboard.md).

## Public deployment

**Stage 12B complete.** [Open Nexus on Render](https://nexus-synthetic-demo.onrender.com). The public demonstration runs without user credentials. Publishing the v1.0.0 release is a separate owner decision.

|Evidence|Result|Scope|
|---|---|---|
|[Implementation PR #12](https://github.com/brandonleekoch/Enterprise_AI_Intelligence/pull/12)|Merged into main at `b535723`|Stage 12A application baseline|
|[Post-merge Validate run #25](https://github.com/brandonleekoch/Enterprise_AI_Intelligence/actions/runs/51883501337)|Both foundation and demonstration passed|GitHub Actions verified the merged code and a container built in CI|
|External smoke testing|Passed, confirmed by the owner|Public Render deployment. No per-route transcript, device breakdown or production latency measurements were supplied.|

The local browser counts and memory figures above and in the [benchmark report](benchmark-results.md) describe controlled runs. External smoke testing does not establish continuous availability, enterprise certification or live inference quality. Use the [external checks](deployment.md#external-checks) after each rollout.

## Reproduction

Use the setup in [deployment](deployment.md), then run the following from a clean checkout.

```bash
bash infra/check.sh
npm --prefix frontend run lint
npm --prefix frontend run build
npm --prefix frontend audit
uvx --from actionlint-py actionlint
CAPTURE=1 bash infra/smoke12.sh
bash infra/edge12.sh
```

For private reproduction, inspect [the protocol](../infra/validate12.sh). It requires a fresh artifacts/final12 directory and runs all partitions including held-out. With a separately authorized review run `bash infra/validate12.sh` then `.venv/bin/python -m infra.independent_search`. Never use repeat runs on this cohort to claim new generalization. Preserve the first result, fix any defects on development fixtures, and obtain a new independent cohort. Keep all raw output private. See [measurements](benchmark-results.md).
