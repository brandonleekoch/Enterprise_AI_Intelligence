# Threat model and data governance

Scope is a single trusted developer using synthetic inputs on loopback. Protect evidence integrity, benchmark confidentiality, credentials and action authority. Treat all future documents, users, model responses and tool returns as untrusted. The current demo has no tool executor, write access to enterprise systems or live credentials.

| Threat | Present boundary | Required before expansion |
|---|---|---|
| Prompt injection | Fixed synthetic instruction | Separate instructions from retrieved text and enforce policy outside models |
| Data leakage | No business inputs | Tenant-scoped retrieval, outbound allowlist and output redaction |
| Credential exposure | No keys needed, tracked file scan | Secret manager, short-lived identity, rotation on exposure |
| Excessive permissions | No operational permissions | Deny by default, grant minimum read scope per task |
| Unauthorized tool execution | Records only | Validate arguments and check actor, resource and tool at dispatch |
| Untrusted outputs | Mock schema validation | Apply domain checks and escape content before display |
| Unsafe autonomous actions | No side effects | Bind human approval to action digest, scope and expiry, prevent replay |
| Evaluation manipulation | Separate records and reviewer check | Authenticate reviewer, isolate labels and append-only scores, audit overrides |
| Sensitive telemetry | Fixed probe fields | Redact before export, restrict access and test for leakage |

Use synthetic fixtures exclusively, including in issues and tests. Never commit customer records, secrets, generated datasets or raw traces. Collect only needed identifiers and measurements. Delete local demo exports when inspection ends. Before persistence define a data owner, purpose, retention deadline and deletion path for each dataset, including backups and derived embeddings. Record access, denials, approvals and changes with actor, timestamp and run linkage in tamper-resistant storage. Investigate unexpected disclosures, revoke affected access and preserve minimal incident evidence.

The local API has no authentication or TLS. Do not expose it publicly. Basic scanning covers tracked files at checkout, excludes ignored content and cannot prove absence of secrets or inspect historical revisions. Dependency audits cover known advisories only.

## Offline benchmark amendment

The lab writes synthetic datasets and reports locally. Keep the ignored output root private and remove it after the agreed research window. Follow [benchmark isolation](benchmarks.md) and publish aggregates only. SHA-256 detects file drift relative to a trusted manifest. Do not treat arbitrary external Parquet, JSON, directories or manifests as trusted inputs. Treat fixture text as data only, including strings that appear to request a change of instructions.
