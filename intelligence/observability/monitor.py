"""Low-cardinality local indicators. IDs appear only in traces."""

from datetime import datetime, timedelta
from typing import Annotated

from pydantic import Field

from intelligence.agents.schema import Run, Strict
from intelligence.analytics.models import Report

type Rate = Annotated[float, Field(ge=0, le=1)]


class Objectives(Strict):
    window_hours: int = Field(24, ge=1, le=8760)
    minimum: int = Field(5, ge=1)
    success: Rate = 0.99
    completion: Rate = 0.98
    max_error: Rate = 0.01
    latency_ms: int = Field(2000, gt=0)
    latency_compliance: Rate = 0.95
    coverage: Rate = 0.95
    critical: Rate = 0


def trace(run: Run, workflow: str | None, correlation: str) -> Report:
    e = run.execution
    kb = (e.output or {}).get("knowledge")
    retrieval = kb.get("trace") if isinstance(kb, dict) else None
    retrieval = retrieval if isinstance(retrieval, dict) else {}
    known = run.provider_latency_ms is not None or e.status == "succeeded"
    return {
        "run": str(e.run_id),
        "agent": run.workflow,
        "workflow": workflow,
        "correlation": correlation,
        "at": run.started.isoformat(),
        "mode": run.mode,
        "provider": e.model.provider,
        "status": e.status,
        "failure": e.error.category if e.error else None,
        "latency_ms": e.usage.latency_ms,
        "provider_ms": run.provider_latency_ms,
        "requests": run.attempts,
        "retries": run.retries,
        "tokens": e.usage.input_tokens + e.usage.output_tokens if known else None,
        "micro_usd": e.usage.estimated_micro_usd
        if known and run.cost_basis != "unknown"
        else None,
        "basis": run.cost_basis,
        "retrieval": retrieval.get("request"),
        "retrieval_ms": retrieval.get("elapsed_ms"),
        "evaluation": None,
        "critical": False,
        "completed": e.status == "succeeded",
        "quality": None,
    }


def health(traces: list[Report], cfg: Objectives, at: datetime) -> Report:
    rows = [
        r
        for r in traces
        if at - timedelta(hours=cfg.window_hours)
        < datetime.fromisoformat(r["at"])
        <= at
    ]
    n = len(rows)
    successes = sum(r["status"] == "succeeded" for r in rows)
    reviewed = [r for r in rows if r["quality"] is not None]

    def indicator(good: int, size: int, target: float) -> Report:
        return {
            "n": size,
            "good": good,
            "value": good / size if size else None,
            "target": target,
            "budget_remaining": good - size * target,
            "status": "insufficient_data"
            if size < cfg.minimum
            else "degraded"
            if good < size * target
            else "healthy",
        }

    metrics = {
        "success": indicator(successes, n, cfg.success),
        "completion": indicator(
            sum(r["completed"] is True for r in rows), n, cfg.completion
        ),
        "error_free": indicator(successes, n, 1 - cfg.max_error),
        "latency": indicator(
            sum(r["latency_ms"] <= cfg.latency_ms for r in rows),
            n,
            cfg.latency_compliance,
        ),
        "coverage": indicator(len(reviewed), n, cfg.coverage),
        "critical_free": indicator(
            sum(not r["critical"] for r in reviewed), len(reviewed), 1 - cfg.critical
        ),
    }
    alerts = [k for k, v in metrics.items() if v["status"] == "degraded"]
    if any(r["critical"] for r in rows):
        alerts.append("critical_evaluation")
    totals = {}
    for field in (
        "requests",
        "tokens",
        "micro_usd",
        "latency_ms",
        "retrieval_ms",
        "provider_ms",
        "retries",
    ):
        vals = [r[field] for r in rows if r[field] is not None]
        totals[field] = {
            "reported": len(vals),
            "sum": sum(vals) if vals else None,
            "mean": sum(vals) / len(vals) if vals else None,
        }
    return {
        "as_of": at.isoformat(),
        "window_hours": cfg.window_hours,
        "metrics": metrics,
        "alerts": alerts,
        "health": "degraded"
        if alerts
        else "insufficient_data"
        if n < cfg.minimum
        else "healthy",
        "sample": n,
        "throughput_hour": successes / cfg.window_hours,
        "retry_rate": sum(bool(r["retries"]) for r in rows) / n if n else None,
        "pass_rate": sum(bool(r["quality"]) for r in reviewed) / len(reviewed)
        if reviewed
        else None,
        "totals": totals,
    }
