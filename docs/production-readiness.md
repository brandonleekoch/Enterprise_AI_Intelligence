# Public demonstration readiness

Scope is an anonymous synthetic portfolio demonstration. Production business use and release signing require separate decisions.

|Control|Evidence and limits|
|---|---|
|Disclosure|The pinned aggregate file and hash are unchanged. Disclosure tests reject raw identifiers, truth paths and prompts. Static mounting is limited to the compiled build. Docker excludes reviewer history, evaluation and generation packages. Inspect every replacement release manually.|
|Authority|Anonymous closed queries, mock-only adapter and server-selected tools. No administrative, approval, arbitrary file, shell, SQL or operational write routes. Role and provider overrides fail validation. Financial controls only recalculate scenarios.|
|Input and time|Bounded Pydantic fields, JSON POST with 4 KiB declared and actual ceiling, transfer encoding rejected, query and path limits, duplicate query rejection. A ten-second application deadline covers response start. It cannot kill synchronous work already scheduled. Limit slow connections at the edge.|
|Network|Trusted host allowlist, no proxy header trust, same-origin checks, no cross-origin grants. Render must supply the external hostname, redirect HTTP and terminate TLS. Offline image tests exercise expected HTTPS Origin, wrong host, wrong scheme and HSTS. No external TLS claim.|
|Browser|Same-origin scripts and fonts, no framing, objects or foreign form actions. Inline styles support React and D3. API responses are no-store, compressed when appropriate. Hashed assets have immutable caching. Documentation endpoints are disabled.|
|Availability|One worker, concurrency cap 32, five-second keep-alive and 12-second graceful shutdown. Global process window of 180 accepted API calls per minute. No distributed quota, per-client fairness or DDoS protection. Readiness validates disk bytes, schema, evidence freshness at freeze and public index presence.|
|Runtime|UID 10001, no capabilities, no privilege escalation and read-only filesystem tested locally. Network-disabled verification covers the demo API. Enforce equivalent egress and filesystem controls where supported. Logs omit access logs, prompts and request bodies. Verify hosting proxy logs independently.|
|Supply chain|Locked uv and npm installs, CI tests, tracked secret scan, pip-audit and npm audit. Review image tags and upstream advisories before each rollout. No image attestation, penetration test or enterprise certification.|

## Decision

[Nexus is live on Render](https://nexus-synthetic-demo.onrender.com). The implementation merged, hosted CI passed and the owner confirmed external smoke testing passed. See the [deployment record](validation-12.md#public-deployment). Publication of v1.0.0 still requires owner approval. A public demo approval never grants an operational deployment approval. See [rollback](deployment.md) and [limitations](known-limitations.md).
