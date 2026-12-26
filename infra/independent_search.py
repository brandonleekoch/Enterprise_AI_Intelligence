"""One-shot private review of reserved ir-1 needs with frozen hybrid defaults."""

import json
from datetime import date
from pathlib import Path

from intelligence.evaluation.retrieval_benchmark import SETS, metrics
from intelligence.retrieval.models import Filters, Search
from intelligence.retrieval.search import index_id, search

root = Path("artifacts/final12")
index = root / "kb.sqlite"
digest = index_id(index)
with (root / "reserved-search.jsonl").open("x") as report:
    for partition in ("validation", "adversarial", "held-out"):
        for need in SETS[partition]:
            at = date(need.year, 6, 1)
            query = Search.model_validate(
                {
                    "query": need.question,
                    "filters": Filters(role=need.role, at=at, cutoff=at),
                    "mode": "hybrid",
                    "k": 3,
                }
            )
            hits = search(index, query, expected=digest)
            ids = [
                f"{c.citation.revision.document}.{c.citation.revision.version}"
                for c in hits.chunks
            ]
            invalid = sum(
                need.role not in c.metadata.access.roles
                or c.metadata.access.classification != "internal"
                or c.citation.revision.document == "VAULT"
                for c in hits.chunks
            )
            result = (
                metrics(ids, need.relevant, 3) if need.relevant else {"empty": not ids}
            )
            print(
                json.dumps(
                    {
                        "partition": partition,
                        "returned": len(ids),
                        "invalid": invalid,
                        "ms": hits.trace.elapsed_ms,
                        "result": result,
                    }
                ),
                file=report,
                flush=True,
            )
