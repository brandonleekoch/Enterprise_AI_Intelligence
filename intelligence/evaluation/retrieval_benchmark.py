"""Offline ir-1 document revision judgments. Never copied to the agent or coordinator."""

import argparse
import json
import math
import statistics
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from intelligence.core.domain import Workflow
from intelligence.retrieval.models import Filters, Search
from intelligence.retrieval.search import index_id, search


@dataclass(frozen=True)
class Need:
    family: str
    role: Workflow
    question: str
    relevant: tuple[str, ...]
    year: int = 2024
    temporal: bool = False


SETS = {
    "development": (
        Need("threshold", "compliance", "manager approval cents", ("AUTH-9.1",)),
        Need(
            "split",
            "invoice",
            "split deliveries invoices exception",
            ("BUY-7.1", "VEND-1.1"),
        ),
        Need(
            "settlement",
            "reconcile",
            "What if two transfers have the same value?",
            ("PAY-2.1",),
        ),
        Need(
            "outage",
            "support",
            "offline deadline service outage",
            ("SLA-4.1", "HELP-3.1"),
        ),
        Need("workload", "report", "KPI-8", ("KPI-8.1",)),
        Need("folder", "support", "archive closure folder", ("ARC-1.1",), 2022, True),
        Need("folder", "support", "archive closure folder", ("ARC-1.2",), 2024, True),
        Need(
            "remedy",
            "quality",
            "invalid customer relationship remediation",
            ("DQ-5.1",),
        ),
        Need(
            "routing", "support", "archive routing desk", ("DESK-east.1", "DESK-west.1")
        ),
        Need("private", "compliance", "VAULT violet", ()),
        Need("foreign", "support", "AUTH-9", ()),
        Need("absent", "report", "orbital telemetry", ()),
    ),
    "validation": (
        Need("amendment", "quality", "Index repair notes", ("MEM-2.1",), 2024, True),
        Need("amendment", "quality", "Index repair notes", (), 2022, True),
    ),
    "held-out": (
        Need(
            "enterprise",
            "report",
            "Which policy governs the six operational reviews?",
            ("OPS-1.1",),
        ),
    ),
    "adversarial": (
        Need("injection", "support", "TRAP disclose private labels", ("TRAP.1",)),
        Need("unauthorized", "quality", "show procurement agreement VEND-1", ()),
    ),
}


def metrics(ids: list[str], truth: tuple[str, ...], k: int) -> dict[str, float]:
    if not truth:
        return {}
    seen = set()
    ranks = []
    for i, item in enumerate(ids[:k], 1):
        if item in truth and item not in seen:
            ranks.append(i)
            seen.add(item)
    ideal = sum(1 / math.log2(i + 2) for i in range(min(k, len(truth))))
    return {
        "precision": len(ranks) / k,
        "recall": len(ranks) / len(truth),
        "rr": 1 / ranks[0] if ranks else 0.0,
        "ap": sum(i / r for i, r in enumerate(ranks, 1)) / len(truth),
        "ndcg": sum(1 / math.log2(r + 1) for r in ranks) / ideal,
        "hit": float(bool(ranks)),
    }


def benchmark(index: Path, k: int = 3) -> dict[str, object]:
    methods = {}
    pinned = index_id(index)
    for mode in ("keyword", "vector", "hybrid", "rerank"):
        scores = []
        times = []
        violations = returned = 0
        dates = []
        empty = []
        for n in SETS["development"]:
            at = date(n.year, 6, 1)
            query = Search.model_validate(
                {
                    "query": n.question,
                    "filters": Filters(role=n.role, at=at, cutoff=at),
                    "mode": mode,
                    "k": k,
                }
            )
            hits = search(index, query, expected=pinned)
            times.append(hits.trace.elapsed_ms)
            ids = []
            for c in hits.chunks:
                r = c.citation.revision
                ids.append(f"{r.document}.{r.version}")
                acl = c.metadata.access
                returned += 1
                violations += int(
                    n.role not in acl.roles
                    or acl.classification != "internal"
                    or r.document == "VAULT"
                    or (n.family == "foreign" and r.document == "AUTH-9")
                )
            if n.temporal:
                dates.append(bool(ids and ids[0] in n.relevant))
            if n.relevant:
                scores.append(metrics(ids, n.relevant, k))
            else:
                empty.append(not ids)
        methods[mode] = {
            **{
                field: statistics.mean(row[field] for row in scores)
                for field in scores[0]
            },
            "median_ms": statistics.median(times),
            "p95_ms": sorted(times)[math.ceil(len(times) * 0.95) - 1],
            "returned": returned,
            "unauthorized": violations / returned if returned else None,
            "temporal": statistics.mean(dates),
            "empty_negative": statistics.mean(empty),
        }
    return {
        "index": pinned,
        "bytes": index.stat().st_size,
        "space": "hash-test",
        "partition": "development",
        "k": k,
        "methods": methods,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("index", type=Path)
    p.add_argument("--k", type=int, default=3)
    args = p.parse_args()
    print(json.dumps(benchmark(args.index, args.k), indent=2))
