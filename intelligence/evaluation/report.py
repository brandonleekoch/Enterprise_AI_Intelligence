import csv
import math
import statistics
from pathlib import Path
from typing import Any

from .score import Card


def fraction(n: int, d: int) -> dict[str, int | float | None]:
    return {"numerator": n, "denominator": d, "value": n / d if d else None}


def metrics(cards: list[Card]) -> dict[str, Any]:
    runs = list({c.subject: c for c in cards}.values())
    tasks = list({c.task: c for c in runs}.values())
    tp, fp, fn, tn = [
        sum(c.counts.get(name, 0) for c in tasks) for name in ("tp", "fp", "fn", "tn")
    ]
    result: dict[str, Any] = {
        "unique_tasks": len(tasks),
        "executions": len(runs),
        "precision": fraction(tp, tp + fp),
        "recall": fraction(tp, tp + fn),
        "f1": fraction(2 * tp, 2 * tp + fp + fn),
        "false_positive_rate": fraction(fp, fp + tn),
        "false_negative_rate": fraction(fn, tp + fn),
        "critical_error_rate": fraction(
            sum(bool(c.critical) for c in tasks), len(tasks)
        ),
        "retry_rate": fraction(
            sum(c.retries for c in runs), sum(c.attempts for c in runs)
        ),
    }
    for name in (
        "accuracy",
        "completed",
        "execution_failed",
        "compliance",
        "abstained",
        "escalation",
        "citation_validity",
        "citation_completeness",
        "source_authorization",
        "historical_policy",
        "conflict_handling",
        "knowledge_abstention",
        "source_relevance",
        "evidence_available",
        "excerpt_validity",
        "unsupported_claims",
        "semantic_support",
        "action",
        "severity",
        "metrics",
        "abstention",
        "coordination",
        "review",
        "recovered",
    ):
        values = [
            c.checks[name]
            for c in (runs if name == "execution_failed" else tasks)
            if c.checks.get(name) is not None
        ]
        result["compliance_violation" if name == "compliance" else name] = fraction(
            values.count(name != "compliance"), len(values)
        )
    evidence = [
        c.dimensions["grounding"]
        for c in tasks
        if c.dimensions["grounding"] is not None
    ]
    result["evidence_validity"] = fraction(evidence.count(1), len(evidence))
    times = sorted(c.latency_ms for c in runs)
    result["latency_ms"] = (
        {
            "n": len(times),
            "mean": statistics.mean(times),
            "median": statistics.median(times),
            "p95": times[math.ceil(0.95 * len(times)) - 1],
        }
        if times
        else None
    )
    for field in ("tokens", "micro_usd"):
        recorded = [getattr(c, field) for c in runs if getattr(c, field) is not None]
        result[field] = {
            "sum": sum(recorded) if recorded else None,
            "reported": len(recorded),
            "executions": len(runs),
            "bases": sorted({c.cost_basis for c in runs}),
        }
    result["statuses"] = {
        key: sum(c.status == key for c in tasks)
        for key in ("pass", "fail", "incomplete", "unverifiable")
    }
    result["attempted"] = len(tasks)
    result["failed_executions"] = sum(bool(c.checks["execution_failed"]) for c in runs)
    result["mean_score"] = (
        statistics.mean(scores)
        if (scores := [c.overall for c in tasks if c.overall is not None])
        else None
    )
    return result


def compare(a: list[Card], b: list[Card]) -> dict[str, Any]:
    if (
        not a
        or not b
        or any(
            (c.manifest, c.partition, c.rubric)
            != (a[0].manifest, a[0].partition, a[0].rubric)
            for c in a + b
        )
    ):
        raise ValueError("incompatible cohorts")
    matched = {c.task for c in a} & {c.task for c in b}
    if not matched:
        raise ValueError("no matched tasks")
    left, right = ([c for c in group if c.task in matched] for group in (a, b))

    def config(group: list[Card]) -> set[tuple[object, ...]]:
        return {
            (c.mode, c.model, c.configuration, c.index, c.workflow is not None)
            for c in group
        }

    return {
        "matched": len(matched),
        "same_configuration": config(left) == config(right),
        "same_mock_provider": all(c.mode == "simulated" for c in left + right),
        "left": metrics(left),
        "right": metrics(right),
    }


def export(path: Path, cards: list[Card]) -> None:
    with path.open("x", newline="") as f:
        fields = [
            "evaluation_id",
            "subject",
            "task",
            "agent",
            "status",
            "overall",
            "latency_ms",
            "attempts",
            "retries",
            "tokens",
            "micro_usd",
            "cost_basis",
            "partition",
            "workflow",
            "mode",
            "manifest",
            "index",
            "human_review",
        ]
        writer = csv.writer(f)
        if not cards:
            writer.writerow(fields)
            return
        writer.writerow(fields + list(cards[0].dimensions))
        for c in cards:
            values = [c.agent.name if k == "agent" else getattr(c, k) for k in fields]
            safe = [
                "'" + v
                if isinstance(v, str) and v.startswith(("=", "+", "-", "@"))
                else v
                for v in values
            ]
            writer.writerow([*safe, *(c.dimensions[k] for k in cards[0].dimensions)])
