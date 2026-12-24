# Enterprise knowledge and grounded operational reviews

## Walkthrough

Use Python 3.12 from the locked environment. Run from the checkout after publishing the README development-only export. Generation requires a fresh directory. Use the same index throughout a workflow.

```bash
uv sync --locked
source .venv/bin/activate
python -m intelligence.retrieval generate --profile development
python -m intelligence.retrieval index
python -m intelligence.retrieval search invoice BUY-7 --mode keyword
python -m intelligence.retrieval search invoice 'split invoices' --mode vector
python -m intelligence.retrieval search invoice 'split deliveries exception' --mode hybrid
python -m intelligence.retrieval search support 'archive closure folder' --at 2022-06-01 --mode rerank > artifacts/historical.json
python -m intelligence.retrieval search support 'archive routing desk'
python -m intelligence.retrieval search report 'orbital telemetry'
python -m intelligence.agents --knowledge artifacts/kb.sqlite batch data/generated/agent-inputs invoice --limit 1 --emit-records
python -m intelligence.orchestration --knowledge artifacts/kb.sqlite --scope data/generated/agent-inputs run enterprise
python -m intelligence.evaluation.retrieval_benchmark artifacts/kb.sqlite --k 3
```

Inspect the historical JSON for ARC-1 revision 1. Use 2024 to see revision 2. The desk query pairs contradictory sources and flags review. The telemetry query yields an empty context and abstention. BUY-7 permits split billing only with matching combined units and distinct numbers. Compare the excerpt with the invoice findings. A terms discrepancy still requires review. The mock exercises citation binding and templates. Genuine interpretation requires an explicitly enabled generation provider as described in [agents](agents.md).

Omit --knowledge for baseline execution. For review, resume or cancellation repeat the global scope, history and knowledge flags before the [workflow command](orchestration.md). Restore the original index if its identity changed. The coordinator can inspect stored results offline. Approval only continues the read-only review.

## Publication and revision management

```mermaid
flowchart LR
  subgraph Publisher
    C[Approved synthetic catalog] --> V[Verify paths, hashes and revisions]
    V --> N[Extract and normalize]
    N --> P[Section spans and embeddings]
    P --> DB[(SQLite snapshot)]
  end
  subgraph Operational
    H[Sealed development task] --> F[Role and temporal filters]
    DB --> F
    F --> R[BM25 and cosine]
    R --> B[Rank, deduplicate and bound]
    B --> M[Untrusted model]
    M --> G[Validate citations and permitted actions]
    G --> J[Run history and graph review]
  end
  subgraph Offline
    Q[Private relevance judgments] --> T[Retrieval metrics]
    DB --> T
  end
```

The deterministic generator uses fixed anchor publications and combinations of fictional departments, sites, shifts, subjects, genres and procedural phases. Each profile extends the same prefix. Anchors include purchase guidance, financial controls, an agreement, an SLA, a knowledge article, approval and reporting rules, remediation standards, a retroactive memo, a restricted directory, opposing archive routes, an inert incident and a duplicate. Other documents cover FAQs, training, historical cases, incidents, departmental and customer procedures. Ambiguity, incomplete evidence, overloaded terms and repeated passages are deliberate. Site and phase combinations are templated. No generated task labels or personal records are used. Current OPS-1 remains authoritative.

Use --folder and --index before the subcommand to isolate profiles. For example, use `python -m intelligence.retrieval --folder artifacts/large generate --profile enterprise` then `python -m intelligence.retrieval --folder artifacts/large --index artifacts/large.sqlite index`. The smoke profile is the default. Indexing extracts, chunks, embeds and publishes in one transaction. Repeating index checks all raw hashes, skips existing publications and removes absent catalog entries. Removing a whole document requires dropping its entire chain. Keep all predecessor revisions for historical lookup. Never withdraw only a latest revision if its predecessor must remain retired. Publish an expired successor or withdraw the chain. Use a new path for snapshot retention. Use index --rebuild after changing chunking or embedding configuration.

The trusted publisher supplies catalog.json following Catalog in intelligence/retrieval/models.py. Each entry names a safe identifier, positive version, predecessor, publication and effective dates, optional exclusive end, format, SHA-256 of original bytes and curated title, kind, authority (0–3), topic, position and ACL. Filenames are DOCUMENT.VERSION.FORMAT. Use the generated catalog as an example. Revision changes require a new version. The approvals and authority live outside document text. Protect catalog and SQLite file permissions, including backups. A writer controlling both can replace data. Hashes are integrity checks without publisher authentication.

Use UTF-8 txt or md, JSON with exactly title and body strings, or a text PDF. Parsing normalizes line breaks, trailing spaces and Unicode NFC. Limits include two million input bytes per file, 200,000 extracted characters, 2,048 chunks and 64 PDF pages. PDF extraction runs in a resource-limited Linux subprocess with a six-second wall timeout. Encrypted, scanned-only and broken files fail. There is no OCR, link fetching, macro execution or document rendering. Do not treat the subprocess as a security sandbox.

## Chunks and vectors

Set index --strategy fixed, sentence, paragraph or section with --size and --overlap in Unicode characters (640 and 32 by default). All honor Markdown heading boundaries and retain nested heading paths. Fixed cuts by length. Sentence prefers terminal punctuation, paragraph prefers blank lines and section tries blank lines, sentences and whitespace in turn. Overlap stays inside the section. Curate each condition and exception together. Sections marked exception, except or unless exceeding the size limit fail for editorial review. This heuristic cannot detect every implicit exception.

Space identifies provider, model, operator-supplied revision, dimensions and L2 normalization. Each vector carries a generation time, chunk checksum and reported usage if available. The default hash-test maps case-folded terms into 128 count buckets. It is a lexical test double. The local Ollama adapter uses loopback /api/embed with an already installed model. OpenAI uses /v1/embeddings with OPENAI_API_KEY from the environment. No endpoint is supplied by a document. Use a separate index and explicitly authorized synthetic inputs only. One call per eligible chunk can be expensive. Example for an already approved local installation, replacing the values with its exact returned model, revision and dimensions:

```bash
space='{"provider":"ollama","model":"MODEL:TAG","revision":"REVISION","dimensions":768}'
python -m intelligence.retrieval --index artifacts/local.sqlite --space "$space" --live index
python -m intelligence.retrieval --index artifacts/local.sqlite --space "$space" --live search support 'availability interruption' --mode hybrid
```

Use provider openai with corresponding metadata only after authorizing external transmission and cost. Identity and dimension mismatches fail. Pin model artifacts separately since a mutable tag can drift. The index digest includes the catalog, configuration, normalized content and ordered chunk/vector identities. Audit timestamps and physical SQLite layout are excluded.

## Retrieval and reasoning

1. The operator search CLI is a trusted inspection interface. Agents use a host-bound task ID, role and requested date from the development export. Both availability cutoff and effective day equal that date. The inspector can set --cutoff separately for retrospective analysis. A retroactive publication must explicitly declare retroactivity. Start is inclusive. The highest effective published revision wins before expiration and ACL checks, preventing fallback around a restricted successor. Optional --document, --version and --kind narrow results.
2. Parameterized SQLite filters enforce role, department, internal classification and OPS-1 applicability. Restricted publications have no searchable body or vector. The reader rechecks access, spans, hashes and dates. Ranking sees only eligible rows. BM25 uses k1 1.2 and b 0.75, identifier and phrase boosts. Vector mode scans positive cosine matches exactly. Hybrid sums reciprocal ranks 1/(60+rank) with one-based ranks. With test vectors, hybrid requires lexical overlap to suppress collisions.
3. Rerank adds curated authority and explicit identifier bonuses. A trusted Reranker callable can supply a bounded local model score in future. No model reranker is shipped. Assembly favors distinct documents, skips repeated checksums and pairs opposing positions on a curated topic at equal authority. If a pair cannot fit, it flags conflict without presenting just one side. Conflict detection depends on catalog annotations. Limit results with --k and --context-bytes. Bytes conservatively budget passage text independently of prompt framing and provider token accounting.
4. Agents request BUY-7 and VEND-1 for invoice terms, PAY-2 for settlement, SLA-4 and HELP-3 for support, DQ-5 for integrity, AUTH-9 for approvals and KPI-8 for reporting, plus shared OPS-1. They use reranked test retrieval or keyword search on other spaces to avoid implicit paid embedding calls. Each receives at most four chunks and 1,100 passage bytes. Missing primary guidance or conflict triggers structured abstention. Deterministic tools keep control of facts, severity and exact cents.
5. The ordinary bounded provider call accepts JSON evidence as untrusted data. The model selects a permitted recommendation, explains applicability in up to 500 characters and supplies a chunk ID plus up to 300 characters of verbatim evidence. The host validates context membership and excerpt containment. Raw model interpretations have no authority. A valid citation establishes provenance only. The claim may still be wrong. Treat all displayed strings as untrusted.
6. Each trace links request, run, optional workflow, configuration, space, index, candidate count, latency, byte usage, conflicts, abstention and selected revisions. Resolve each kb/ reference via chunk ID, normalized document checksum, section, half-open character offsets, passage checksum, publication period and ingestion timestamp. Model usage remains on Execution. Retrieval failures surface at stage knowledge with a classified error. The search CLI deliberately exports text. Store those files privately. Routine graph events omit queries and passages.

```mermaid
sequenceDiagram
  participant S as Supervisor
  participant A as Task worker
  participant K as Read-only knowledge
  participant P as Provider
  S->>A: Authorized assignment and pinned index
  A->>K: Scoped question and task cutoff
  K-->>A: Eligible passages and trace
  A->>P: Facts and bounded evidence
  P-->>A: Untrusted structured output
  A->>A: Validate action, excerpt and citation
  A-->>S: Run, evidence references and uncertainty
  S->>S: Aggregate and interrupt on uncertainty
  S->>A: Dependent assignment with same-case references
  A->>K: Independently authorize recipient context
```

The supervisor consolidates child citations in briefings, records retrieval events and propagates review through existing graph transitions. The receiving model sees only the intersection of handoff IDs with its own authorized retrieval. No model can issue SQL or expand scope. See [security](security.md), [decision](adr/006-knowledge.md) and [measured retrieval results](validation-05.md).
