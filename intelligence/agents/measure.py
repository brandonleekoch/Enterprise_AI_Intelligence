"""Summarize operational reliability in JSON Lines without loading any labels."""

import json
import math
import sys
from collections import Counter
from collections.abc import Iterable
from statistics import median

from intelligence.agents.schema import Run


def summarize(records: Iterable[str]) -> dict[str, object]:
    seen = set()
    counts: Counter[str] = Counter()
    workflows: Counter[str] = Counter()
    latency = []
    groups = set()
    for line in records:
        run = Run.model_validate_json(line)
        e = run.execution
        if e.run_id in seen:
            raise ValueError("duplicate run")
        seen.add(e.run_id)
        groups.add((run.mode, e.model.provider, e.model.model, run.scope_sha256))
        if len(groups) != 1:
            raise ValueError("summarize one scope and model mode at a time")
        workflows[run.workflow] += 1
        counts["success"] += int(e.status == "succeeded")
        counts["valid_output"] += int(e.output is not None)
        counts["escalated"] += int((e.output or {}).get("escalate") is True)
        counts["abstained"] += int(
            (e.output or {}).get("outcome") in ("insufficient", "conflicting")
        )
        counts["conflicts"] += int((e.output or {}).get("outcome") == "conflicting")
        counts["tools"] += len(e.tools)
        counts["tool_success"] += sum(t.status == "succeeded" for t in e.tools)
        counts["provider_errors"] += len(run.provider_errors)
        counts["requests"] += run.attempts
        latency.append(e.usage.latency_ms)
    if not latency:
        raise ValueError("no records")
    latency.sort()
    return {
        "mode_provider_model_scope": groups.pop(),
        "counts": dict(counts),
        "workflows": dict(workflows),
        "runs": len(seen),
        "median_ms": median(latency),
        "p95_ms": latency[math.ceil(len(seen) * 0.95) - 1],
    }


if __name__ == "__main__":
    print(json.dumps(summarize(sys.stdin), indent=2))
