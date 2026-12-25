# Local role and permission matrix

The identity directory is a deterministic test fixture. A trusted caller selects an actor. Anyone who can run arbitrary commands under the reviewer's OS user can impersonate a fixture. Never place this CLI behind an unauthenticated web endpoint.

|Role|Fixture|Service rights|
|---|---|---|
|Platform administrator|root|Initialize once, inventory, suspend|
|Governance administrator|steward|Inventory, full oversight reports, policy versions, model restriction, lifecycle, incident administration, trace expiration|
|Agent developer|builder|Inventory, start testing, submit for approval|
|Business operations|ops|Request and dispatch approved cross-department development work|
|Business operations|support_desk|Request and dispatch Customer Support work only|
|Independent evaluator|qa|Inventory, assessment and publication of approved development aggregates with registered pricing|
|Financial analyst|cost|Register the approved synthetic pricing fingerprint|
|Auditor|audit|Inventory, full reports, ordered audit history|
|Executive viewer|board|Aggregate health, incident counts and brief access to published aggregate intelligence|
|Human reviewer|checker, alternate|Inventory, pending requests, review, request and dispatch development work subject to separation of duties|

Unknown identities and unlisted rights are denied. The worker has no fixture identity. No operation grants raw label access. Reviewers cannot review their own requests. Actual approval also requires a current version, matching state revision, unexpired grant, valid payload digest and correct lifecycle. Dispatch requires the original requesting identity. SQLite serializes consumption before side effects. The local decision codes are evidence_checked, scope_confirmed, mitigation_verified and insufficient_evidence. They replace free-text justification to keep sensitive text out of logs.

## Enforcement layers

1. The service checks roles before opening task exports or looking up evaluator histories. Operational admissions check every selected assignment's department. The Host independently verifies the export and task relationship.
2. The service snapshots the selected IDs, manifest, scope hash, model configuration, budget and optional knowledge index. It rejects unsupported models, unavailable agents, prohibited tools and disallowed objectives. Elevated review covers high-risk scopes, soft budget exceptions, prior governance signals and open incidents.
3. The gateway rechecks policy, expiration and scope at dispatch, and checks authorization again before individual tool reads, retrieval and model calls. Existing fixed projections, parameterized queries, retrieval access and temporal controls remain authoritative. No grant can authorize a write.
4. Activation requires independent evidence and a separate deployment decision. A suspended agent must return to testing via reviewed reactivation. No role can force an ineligible deployment. Versioned policy restrictions can only narrow the operational tool registry.

For an enterprise deployment replace the fixture mapper with a trusted identity adapter validating issuer, audience, signature, expiry, tenant and group membership. Derive department and role from managed directory data. Require step-up authentication and separate approval principals for high-risk actions. Bind short-lived worker identities to signed job envelopes and isolate reviewer databases with separate service accounts.
