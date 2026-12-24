"""Local controlled mock experiment. Simulated decisions only on newly created mock threads."""

import argparse
import json
import math
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from statistics import median
from time import perf_counter
from typing import Any

from intelligence.tools.host import Host

from .contracts import Budget, Decision, Request
from .journal import Journal
from .service import Coordinator
from .supervisor import OBJECTIVES


def measure(scope: Path, history: Path, samples: int) -> list[dict[str, Any]]:
    if not 1 <= samples <= 10:
        raise ValueError("use one to ten matched samples")
    service = Coordinator(scope, history)
    observations = []
    with closing(Host(scope)) as source:
        for i in range(1, samples + 1):
            for objective, allowed in OBJECTIVES.items():
                tasks = source.paired_selection(allowed, i)
                for width in (1, 3) if i % 2 else (3, 1):
                    start = perf_counter()
                    wid = service.create(
                        Request(
                            objective=objective,
                            tasks=tasks,
                            budget=Budget(concurrency=width),
                        )
                    )
                    snap = service.drive(wid)
                    reviews = 0
                    while snap.state.review:
                        if (
                            snap.state.request.provider.provider != "mock"
                            or reviews >= 8
                        ):
                            raise ValueError("unexpected review state")
                        reviews += 1
                        snap = service.drive(
                            wid,
                            decision=Decision(
                                workflow_id=wid,
                                binding=snap.state.review.binding,
                                decision="continue",
                                reviewer="simulated benchmark operator",
                                reason="mock-only test continuation",
                                timestamp=datetime.now(UTC),
                            ),
                        )
                    elapsed = round(1000 * (perf_counter() - start), 2)
                    ledger = Journal(history, wid)
                    tools = [
                        t
                        for p in snap.state.progress
                        if p.execution
                        for t in ledger.run(p.task).execution.tools
                    ]
                    observations.append(
                        dict(
                            workflow=str(wid),
                            objective=objective,
                            rank=i,
                            width=width,
                            status=snap.state.status,
                            latency_ms=elapsed,
                            reviews=reviews,
                            tools=len(tools),
                            successful_tools=sum(
                                t.status == "succeeded" for t in tools
                            ),
                            **snap.state.consumed.model_dump(exclude={"version"}),
                        )
                    )
    return observations


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("scope", type=Path)
    parser.add_argument("history", type=Path)
    parser.add_argument("--samples", type=int, default=3)
    args = parser.parse_args()
    rows = measure(args.scope, args.history, args.samples)
    results = {}
    for width in (1, 3):
        group = [r for r in rows if r["width"] == width]
        times = sorted(r["latency_ms"] for r in group)
        totals = {
            k: sum(r[k] for r in group)
            for k in (
                "reviews",
                "tools",
                "successful_tools",
                "executions",
                "requests",
                "tokens",
                "retries",
                "steps",
                "micro_usd",
            )
        }
        results[width] = dict(
            total_ms=sum(times),
            median_ms=median(times),
            p95_ms=times[math.ceil(len(times) * 0.95) - 1],
            completed=sum(r["status"] == "completed" for r in group),
            **totals,
        )
    print(json.dumps({"mode": "mock", "results": results, "runs": rows}, indent=2))
