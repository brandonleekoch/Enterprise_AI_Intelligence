# 006 · Local evidence retrieval (accepted)

The synthetic publisher owns the catalog and immutable revision hashes. The operational host owns the role and task date. A separate offline researcher owns query judgments. Keeping these capabilities separate protects the OPS-1 baseline and permits comparisons with retrieval disabled.

Use SQLite transactions, normalized text offsets, BM25 and exhaustive cosine search. One snapshot is easy to reproduce and mount read-only. The tradeoff is a scan over eligible passages and repeated parsing. Pypdf is the only added dependency. No service or learned model is needed for the default path.

The kb-1 catalog and ir-1 retrieval configuration use v1 contracts. Add optional knowledge to Result and Brief, optional corpus and index to coordinator identity and a knowledge failure stage. Existing artifacts without those fields remain readable. Baseline agent output omits knowledge to preserve output hashes. Shared Digest and Workflow types retain their original imports. Pin the logical index on creation and recheck it on resume and during each search. Keep one bounded agent generation within existing allocations. The supervisor handles evidence conflicts through its existing uncertainty interrupt.

For PostgreSQL, store publications, ACLs, immutable chunks and vectors in separate tables keyed by snapshot and space. Apply row-level security using authenticated role and scope, then resolve effective revisions before ranking. Use pgvector vector(d) and cosine distance per space. Compare exhaustive results and authorization to this implementation before testing approximate HNSW or IVFFlat indexes. Approximate search can miss neighbors, particularly under selective filters. No pgvector deployment is included.
