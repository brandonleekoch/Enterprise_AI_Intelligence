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

## Operational agent boundary

Publish using the [trusted preparation command](agents.md). The runner requires an exact file inventory and SHA-256 receipt for syn-1 development data. It rejects symlinked files, unexpected tables, wrong cohorts and orphan families. It disables DuckDB external access after ingesting the local snapshot. The receipt is unsigned. Trust the publisher and mount data immutably. Do not accept arbitrary directories, receipts or third-party Parquet. Application checks alone cannot isolate Python code running with workspace permissions.

For stronger isolation on Linux build the dedicated target and use the wrapper below. It omits synthetic, evaluation and API modules. It runs without network, capabilities or writable root, with no new privileges, temporary output storage and one read-only input mount. The host captures JSON Lines. Local and remote providers are intentionally unreachable in this mode.

```bash
docker build -f infra/Dockerfile --target agent -t enterprise-ai:agent .
mkdir -p artifacts
bash infra/agent.sh data/generated/agent-inputs invoice --limit 2 > artifacts/isolated.jsonl
```

Use a non-root account with Docker access. The wrapper maps the calling numeric UID for private export readability. Root callers fall back to UID 10001, which must be able to read the export. Linux bind permissions, Docker Desktop file sharing and rootless UID mappings may differ. The optional build-time CA mount is documented in README. The normal API image is not the isolated agent target.

Keep prompts, raw ticket content and credentials out of logs. Inert hostile text never grants capabilities. The model has no tool invocation channel. Treat even a schema-valid recommendation as untrusted human decision support. The local CLI is a trusted operator interface, not a multi-tenant authorization service.

## Coordinator boundary

Only the trusted publisher sees the source manifest. The coordinator consumes the same reduced export as the agents. Never mount a benchmark root, workspace or private label store. Each in-process worker owns a fresh Host and provider. A validated handoff is a scheduling dependency with minimal issue context. It grants no read permission. SQL remains in the trusted host. Python threads are not security principals. The application trusts its own code and the publisher.

Use the dedicated non-root target for network-disabled mock work. Mount one read-only scoped export and a separate empty directory for the coordinator's private SQLite state. The wrapper rejects nested directories and requires a new or previously initialized history directory. Use only trusted host paths. Linux UID, Docker and CA requirements from the agent section also apply.

```bash
docker build -f infra/Dockerfile --target coordinator -t enterprise-ai:coordinator .
bash infra/workflow.sh data/generated/ops4 artifacts/isolated-workflow run financial --stop-after schedule
bash infra/workflow.sh data/generated/ops4 artifacts/isolated-workflow resume WORKFLOW_UUID
```

The container drops capabilities, disables networking, uses a read-only root and allows writes to temporary storage and private history. No synthetic generation or evaluation code is copied to this target. Local runs outside Docker depend on OS permissions. Checkpoints, exports and reviewer names are private, unsigned and unencrypted. The local reviewer interface offers no identity verification. See [recovery guidance](recovery.md).

## Knowledge snapshot boundary

Publish synthetic snapshots from trusted catalogs only. Protect catalog approval, source directories and SQLite files from concurrent untrusted writers. Restrict access to histories and exports containing short excerpts. Keep snapshots for replay only as long as necessary and remove obsolete copies, journals and backups together. Rebuild to a fresh location when deleting sensitive material. SQLite deletion alone is not secure erasure.

For the network-disabled images described above set EAI_KNOWLEDGE_INDEX to the trusted SQLite file before invoking infra/agent.sh or infra/workflow.sh. The wrappers mount it read-only at /kb.sqlite. Never mount the publisher, private benchmark code, answers or the repository. The offline comparison package and generators are excluded from agent and coordinator images. The trusted process can read internal documents for multiple roles. Role checks are application controls within that process. Local checkout users can inspect files and choose inspector roles. Production requires authenticated retrieval, process separation and tenant enforcement.

Retrieved text, claims and prompts cannot grant tool permissions. Even a syntactically valid interpretation might repeat hostile text or misstate a rule. Escape output and never execute it. Use the [knowledge guide](knowledge.md) for publication checks, temporal isolation, citation validation and explicit provider opt-in.

## Independent review boundary

Treat the lab, labels, answers, opinion files, snapshots and assessment database as private synthetic research material. The worker receives only a scoped publication, assignment IDs, provider settings and optionally a knowledge snapshot. The development publisher remains the default. A separate benchmark invocation requires an explicit partition opt-in outside development. Do not place reviewer artifacts in a worker export or bind a parent folder into a container.

For stronger separation run a mock benchmark with --container on Linux. Both operational targets exclude the synthetic and evaluation packages. Only the fresh output mount is writable outside disposable temporary storage. The private journal of assessments stays on the reviewer side. The ordinary subprocess is suitable for trusted local code only. Filesystem permissions under a shared account do not prevent hostile code reading other local directories.

Worker environments are allowlisted. Keep the optional worker key EAI_WORKER_OPENAI_API_KEY distinct from the reviewer's OPENAI_API_KEY. No key is serialized in a job. Never supply private labels to a model. The optional judge receives untrusted output fields, has no tools, and produces bounded advisory ratings only. Persisting a human opinion neither authenticates a principal nor changes the deterministic verdict. Use distinct OS accounts, signed snapshots, access-controlled storage and retention controls for stronger deployments.

## Milestone 9 control plane

The [current threat model](threat-model.md) adds administration, governance decisions, operational revocation and reviewer storage to the earlier milestone-specific protections. The [role matrix](access-control.md) applies to the governed service. Actor names are local fixtures. Do not expose developer CLIs, raw Python, container administration or private files to untrusted users. Run the [isolation checks](validation-09.md) before relying on a local image. Audit records are tamper-evident within a trusted installation. A reviewer with filesystem control could rewrite the entire chain.

## Executive boundary

The local board fixture has aggregate brief access. QA publication uses an independent permission. Model choices cannot change filters, execute code, write policy or introduce numerical values. Current controls take precedence over forecast benefits. The authenticated host must protect publication and audit storage from the caller and restrict access to trusted operators. Local CLI users with direct filesystem access are inside that trust boundary. The chain provides tamper evidence only. Prompt screening is incomplete. Limit provider egress and use only synthetic text. See [executive controls](executive-agent.md).

## Synthetic web projection

The [web demo](demo-mode.md) serves only checksum-pinned synthetic summaries. Its fixed executive replay capability cannot impersonate a reviewer or request a live provider. Reporting remains advisory. Private administration, historical record access and candidate publication stay outside HTTP. Same-origin checks are an additional boundary, never proof of identity.
