# Synthetic demonstration mode

Use Python 3.12 through uv, Node 24 and npm 11. From a fresh clone, run in Bash.

```bash
uv sync --locked
uv run --locked python -m intelligence.api.snapshot
npm --prefix frontend ci
uv run --locked uvicorn intelligence.api.main:app --host 127.0.0.1 --port 8031 --no-access-log
```

In a second terminal run `npm --prefix frontend run dev`. Open http://127.0.0.1:5173. No key, database server or model download is needed. The initial dependency installation uses the package registries.

## Release preparation

The repository includes intelligence/api/demo.json and demo.sha256. The preparation command verifies the pinned bytes, resolves public IDs, validates the catalog and graph contracts and checks the 30-day evidence rule relative to freeze time. It materializes artifacts/demo11.json for inspection. The API independently performs this same deterministic preparation in memory. Removing the generated copy has no effect. No clock shifting of historical observations occurs. An old snapshot remains historical and cannot attest to current deployment eligibility.

For a new release the trusted reviewer can reproduce [development histories](validation-06.md), [publish reviewed cohorts](executive-agent.md) and run the following separately from the public process.

```bash
python -m intelligence.governance.dashboard "$G" "$STORE" > artifacts/candidate.json
```

Inspect candidate field names and contents, cost reconciliation, populations, benchmark identifiers and governance history before replacing a release. Recompute demo.sha256 with sha256sum in intelligence/api. Regeneration produces new IDs and timings. Recheck any accompanying report narrative and baseline-specific integration expectations before release. Repeated preparation of the pinned release preserves its measurements.

## Trust and hosting

The public surface is one anonymous capability limited to this synthetic release. It has no actor selector, administrative commands, arbitrary database interface, filesystem selection, paid inference or access to reviewer tables. The process uses the standard mock only. The browser receives synthetic aggregates, sanitized graph structure, illustrative financial parameters and report provenance. The assistant rejects unsupported evidence. These controls provide no production identity or tenant isolation.

The API checks request origins when supplied, caps POST payloads at 4 KiB and accepts JSON. A process-wide rolling limit of 180 API requests per minute returns 429. It provides basic resource protection only. Validation errors omit submitted values. The checksum detects unintended changes assuming trusted source control. Audit status is historical at publication. No live incident or human approval is performed. Keep request bodies out of access logs.

For future hosting, serve frontend/build on the same origin as the reverse proxy, preserve Host and trusted scheme, map /api/v1 and the readiness probe to the ASGI service, enforce TLS, host validation, restrictive asset policy and per-client limits, and use a read-only release image with no reviewer volumes or credentials. Exclude developer servers and interactive API docs from internet access. Validate container capacity and isolation before publishing. No deployment was made.
