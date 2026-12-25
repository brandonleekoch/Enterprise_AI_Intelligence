# Threat model for governed development

## Protected assets and assumptions

Protect synthetic task scopes, knowledge histories, independent adjudication, benchmark separation, usage records, budgets, price books, workflow checkpoints, authorization decisions and audit history. Trusted components are the local publisher, fixture identity adapter, governance service, reviewer host and installed code. Treat model output, retrieved text, task descriptions, proposed actions and external files as untrusted. The trust boundary excludes arbitrary code execution as the reviewer.

|Attack surface|Control|Residual exposure|
|---|---|---|
|Actor impersonation or role injection|Closed directory, fixed rights, department checks, no direct grant from model data|Fixture selection is unauthenticated|
|Unauthorized labels or cross-case reads|Development export, hash checks, scoped typed tools, no general SQL, separate worker image allowlists|A publisher with full disk access can substitute artifacts|
|Indirect instructions and unsupported claims|No executable document instructions, structured output, corroborated evidence, independent gates|A cited claim can still be misleading|
|Cross-department knowledge and future policies|Role, department, cutoff, effective period, trusted index ID and optional allowlist|A malicious authorized document can poison context|
|Stale decisions or replay|Policy revision, state revision, expiration, exact payload hash, single-use transaction, LangGraph action binding|A crash after consumption can strand work|
|Excessive budget or unauthorized continuation|Mock-only provider, request and retry caps, original LangGraph reservations, reviewer checkpoint|An in-progress call cannot be recalled|
|Audit editing and rollback|Per-event hash chain, consecutive sequence, state digest and head in same transaction|Database replacement or full chain recomputation requires external detection|
|Sensitive telemetry and cost manipulation|Fixed log fields, actor aliases, separate cost role, registered price fingerprint, evidence hashes|Local OS owner can read private databases and historical reports|
|Container and dependency compromise|Non-root read-only tests, isolated network, dropped capabilities, locked packages, CI audit and secrets scan|No hardware isolation or continuous image attestation|

## Operating boundary

The governed dispatcher is trusted Python code with direct callbacks. The callbacks stay outside model content. A local managed run is not sandboxed against malicious Python inside that process. The restricted Docker targets are a separate isolation path for published data. They contain no administration service or private data mounts. Their isolation tests do not establish remote policy enforcement. Earlier standalone CLIs and low-level classes remain developer interfaces. Restrict direct execution and filesystem access when enforcing the gateway. Never expose a Docker socket or reviewer home to a worker.

The service creates its private directory with mode 0700 and database with mode 0600. Verify permissions on preexisting directories, exported files and backups. Use only synthetic pricing and development examples. No paid service, provider key or internet access is required for governance. Build and package audits may require network access.

Before deployment use authenticated service identities, centralized secret management, signed release and data manifests, network-denied worker pools, authenticated policy checks at every remote operation, external audit anchoring, reviewed recovery procedures, backup retention and deletion controls, monitoring of denied activity and independent penetration testing. No certification or regulatory conclusion is asserted.
