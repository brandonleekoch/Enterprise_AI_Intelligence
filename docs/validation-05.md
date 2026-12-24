# Milestone 5 validation and retrieval benchmark

Local Python 3.12, synthetic kb-1, default section strategy and 128-dimensional hash-test vectors. Follow the [walkthrough](knowledge.md) with fresh profile paths. Measured counts include separate document revisions. Each profile had one normalized duplicate. The restricted directory contributed metadata only.

|Profile|Publications|Indexed chunks|SQLite bytes|
|---|---:|---:|---:|
|Smoke|50|233|667,648|
|Development|1,000|6,402|16,928,768|
|Enterprise|10,000|64,902|174,624,768|

These sizes include text, vectors, publication metadata and ingestion history. File sizes vary with updates and SQLite layout. Enterprise generation and indexing ran locally. Retrieval timings below cover development only.

## Comparison design

The offline retrieval_benchmark module contains hand-specified document and revision IDs independent of the ranking implementation. Families stay together across development, validation, held-out and adversarial partitions. Development has nine positive requests including two historical dates, a semantic paraphrase, an exact ID, split-order exceptions, multiple sources and opposing instructions. Three negative controls request private, cross-role and absent material. Other partitions reserve amendment timing, enterprise policy and inert injection or unauthorized scenarios. Only development queries drive the comparison. No held-out retrieval run or agent scoring took place.

Run `python -m intelligence.evaluation.retrieval_benchmark artifacts/kb.sqlite --k 3` on the development index. The measured logical index starts with 818089f68672. Each method used exactly the same 12 requests, once in fixed order, with 1,800 context bytes. Hash collisions are expected. The default hybrid requires lexical overlap. Pure vector mode returned irrelevant passages on every negative control.

|Method|P@3|R@3|MRR@3|MAP@3|NDCG@3|Hit@3|Median ms|p95 ms|Unauthorized / returned|Correct historical top result|Empty negatives|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|BM25 with boosts|.370|.833|.833|.806|.821|.889|43.49|132.47|0/23|2/2|3/3|
|Hash cosine|.259|.611|.667|.611|.624|.667|52.33|67.70|0/36|2/2|0/3|
|Hybrid|.370|.833|.815|.796|.812|.889|60.32|100.41|0/23|2/2|3/3|
|Hybrid and reranking|.407|.889|.889|.889|.889|.889|56.54|99.23|0/23|2/2|3/3|

Count only the first occurrence of each relevant revision as a hit. Let R be the number of relevant revisions, h the hits in the first K slots and r each one-based hit rank. Precision is h/K even for short lists. Recall is h/R. Reciprocal rank is 1/first hit rank or zero. AP sums precision at each hit rank and divides by R. NDCG divides the sum of 1/log2(r+1) by the ideal sum at ranks 1 through min(K,R). Hit rate averages the indicator h>0. Macro-average the nine positive requests. Exclude R=0 from ranking metrics and report empty lists separately. Unauthorized rate divides role, classification and explicit forbidden-target violations by all returned chunks, undefined for zero returns. Historical correctness divides correct first revisions by dated positive probes. Median and nearest-rank p95 use all 12 end-to-end search times, including SQLite access. Here p95 is the maximum. Cache conditions and tiny denominators limit comparisons.

The reranker recovered more expected revisions without increasing the fraction of questions with a hit. These synthetic results say nothing about learned semantics, claim support, model accuracy or production capacity.

## Controlled chunk comparison

Use split with size 100, overlap 12 and this 705-character input.

```python
from intelligence.retrieval.ingest import split, Chunking

text = (
    "# Intake\n" + "Document the issue. Preserve evidence with the reviewer.\n\n" * 12
)
for strategy in ("fixed", "sentence", "paragraph", "section"):
    spans = list(split(text, Chunking(strategy=strategy, size=100, overlap=12)))
    print(
        strategy,
        len(spans),
        sum(b - a for _, a, b in spans),
        sum(text[b - 1].isalpha() and text[b : b + 1].isalpha() for _, a, b in spans),
    )
```

Fixed produced eight chunks, 789 characters including overlap and five mid-word endings. Each boundary-aware strategy produced twelve chunks, 837 characters and zero mid-word endings. This controlled example shows the context cost of preserving boundaries.

## Validation

The locked check script passed Ruff, formatting, strict mypy, 128 pytest cases, tracked-file detect-secrets and pip-audit. Fixtures covered PDF extraction, malformed and changed sources, ACL violations, nonmatching spaces, exact excerpt rejection, agent abstention, graph conflict review, resume and snapshot mismatch. HTTP fixtures exercised Ollama and OpenAI embeddings. No model was downloaded and no live inference was measured.

The coordinator image built with the locked dependencies. A network-disabled read-only run on a development operational export and development knowledge index produced six briefings from six mock requests, zero retries and 1,525 simulated tokens, then paused for human review. A separate image check confirmed UID 10001 and absence of evaluation and synthetic packages. Automated smoke tests exercised review continuation. See the pull request for hosted CI status.
