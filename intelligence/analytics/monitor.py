"""Frozen reference windows and descriptive process monitoring, never autonomous intervention."""

from collections import defaultdict
from datetime import UTC, date, timedelta
from statistics import mean, median, pstdev

import numpy as np

from .models import METRICS, Observation, Policy, Report, signal
from .profile import critical
from .statistics import components, grouped, verify


def bucket(r: Observation, cfg: Policy) -> date:
    d: date = getattr(r, cfg.clock).astimezone(UTC).date()
    if cfg.period == "month":
        return d.replace(day=1)
    return d - timedelta(days=d.weekday()) if cfg.period == "week" else d


def advance(d: date, cfg: Policy) -> date:
    if cfg.period == "month":
        return date(d.year + int(d.month == 12), d.month % 12 + 1, 1)
    return d + timedelta(days=7 if cfg.period == "week" else 1)


def points(rows: list[Observation], cfg: Policy) -> list[list[Observation]]:
    by: dict[date, dict[str, Observation]] = defaultdict(dict)
    for r in sorted(rows, key=lambda r: (getattr(r, cfg.clock), r.id)):
        by[bucket(r, cfg)][r.task] = r
    day = min(by)
    end = max(by)
    out = []
    while day <= end:
        out.append(list(by[day].values()))
        if len(out) > 10000:
            raise ValueError("period range too large")
        day = advance(day, cfg)
    return out


def robust(base: list[float], value: float, cfg: Policy) -> Report | None:
    if len(base) < cfg.minimum:
        return None
    center = median(base)
    mad = median(abs(v - center) for v in base)
    low, high = np.percentile(base, [25, 75]).tolist()
    gap = high - low
    z = 0.67448975 * (value - center) / mad if mad else None
    extreme = value < low - cfg.iqr * gap or value > high + cfg.iqr * gap
    if not (gap > 0 and extreme and z is not None and abs(z) >= cfg.mad):
        return None
    return {
        "baseline": center,
        "current": value,
        "difference": value - center,
        "direction": "increase" if value > center else "decrease",
        "robust_z": z,
        "mad": mad,
        "iqr": gap,
        "baseline_n": len(base),
    }


def measure(rows: list[Observation], metric: str) -> float | None:
    values = [v for r in rows if (v := r.value(metric)) is not None]
    return mean(values) if values else None


def deterioration(k: str, delta: float, cfg: Policy) -> bool:
    if k in ("mix", "abstention", "escalation", "spread"):
        return abs(delta) >= cfg.threshold(k)
    return (
        delta if k in ("critical", "failure", "latency") else -delta
    ) >= cfg.threshold(k)


def trend(points: list[float | None], cfg: Policy) -> Report:
    vals = []
    for v in reversed(points):
        if v is None:
            break
        vals.append(v)
    vals.reverse()
    if len(vals) < cfg.baseline + cfg.window:
        return {"status": "insufficient_data"}
    slope = float(np.polyfit(np.arange(len(vals)), vals, 1)[0])
    change = None
    if len(vals) >= 2 * cfg.baseline:
        costs = []
        for i in range(cfg.baseline, len(vals) - cfg.baseline + 1):
            cost = i * pstdev(vals[:i]) ** 2 + (len(vals) - i) * pstdev(vals[i:]) ** 2
            costs.append((cost, i))
        cost, i = min(costs)
        total = len(vals) * pstdev(vals) ** 2
        if total > 1e-12 and cost < 0.5 * total:
            change = len(points) - len(vals) + i
    return {
        "status": "descriptive",
        "periods": len(vals),
        "slope": slope,
        "direction": "flat" if abs(slope) < 1e-10 else "up" if slope > 0 else "down",
        "change_index": change,
    }


def monitor(rows: list[Observation], cfg: Policy) -> Report:
    verify(rows)
    periods = points(rows, cfg)
    start = min(bucket(r, cfg) for r in rows)
    table: list[Report] = []
    keys = (*METRICS, "mix", "spread")
    smooth: dict[str, float] = {}
    for i, group in enumerate(periods):
        vals = {k: measure(group, k) for k in METRICS}
        complexity = [r.complexity for r in group if r.complexity is not None]
        vals["mix"] = mean(float(v > 1) for v in complexity) if complexity else None
        scores = [v for r in group if (v := r.value("score")) is not None]
        vals["spread"] = pstdev(scores) if len(scores) > 1 else None
        rolling = {}
        volatility = {}
        for k, v in vals.items():
            if v is None:
                smooth.pop(k, None)
            else:
                smooth[k] = cfg.alpha * v + (1 - cfg.alpha) * smooth.get(k, v)
            recent = [
                item["values"][k] for item in table[max(0, i - cfg.window + 1) :]
            ] + [v]
            if len(recent) == cfg.window and None not in recent:
                rolling[k] = mean(recent)
                volatility[k] = pstdev(recent)
        table.append(
            {
                "period": str(start),
                "volume": len(group),
                "clusters": len(set(components(group).values())),
                "values": vals,
                "rolling": rolling,
                "rolling_error": 1 - rolling["accuracy"]
                if "accuracy" in rolling
                else None,
                "ewma": smooth.copy(),
                "volatility": volatility,
            }
        )
        start = advance(start, cfg)
    reference = table[: cfg.baseline]
    base = [r for group in periods[: cfg.baseline] for r in group]
    alerts = critical(rows)
    anomalies: list[Report] = []
    result: Report = {
        "series": table,
        "alerts": alerts,
        "anomalies": anomalies,
        "baseline": {},
        "status": "insufficient_data",
        "trends": {},
        "clock": cfg.clock,
        "limitations": "Descriptive screening only. Dependence, volume and mix shifts can explain changes. No longitudinal hypothesis tests.",
    }
    if len(table) < cfg.baseline + 1 or any(
        t["clusters"] < cfg.minimum for t in reference
    ):
        return result
    base_clusters = components(base)
    if len(set(base_clusters.values())) < cfg.minimum:
        return result
    result["status"] = "monitoring"
    for k in keys:
        series = [t["values"][k] for t in table]
        initial = series[: cfg.baseline]
        if None in initial:
            continue
        if k in METRICS and any(
            len(grouped(g, k, base_clusters)) < cfg.minimum
            for g in periods[: cfg.baseline]
        ):
            continue
        center = mean(initial)
        sigma = pstdev(initial)
        low, high = center - cfg.sigma * sigma, center + cfg.sigma * sigma
        result["baseline"][k] = {
            "mean": center,
            "sd": sigma,
            "limits": [low, high] if sigma else None,
            "n": len(base),
            "periods": cfg.baseline,
        }
        result["trends"][k] = trend(
            [
                v if t["clusters"] >= cfg.minimum else None
                for v, t in zip(series, table, strict=True)
            ],
            cfg,
        )
        streak = 0
        last = -cfg.cooldown
        for end in range(cfg.baseline + cfg.window, len(table) + 1, cfg.window):
            window = table[end - cfg.window : end]
            current = [r for g in periods[end - cfg.window : end] for r in g]
            ids = components(current)
            if any(
                t["clusters"] < cfg.minimum or t["values"][k] is None for t in window
            ) or (
                k in METRICS
                and any(
                    len(grouped(g, k, ids)) < cfg.minimum
                    for g in periods[end - cfg.window : end]
                )
            ):
                streak = 0
                continue
            value = mean(t["values"][k] for t in window)
            delta = value - center
            outside = value < low or value > high
            streak = streak + 1 if outside and deterioration(k, delta, cfg) else 0
            if streak >= cfg.persistence and end - last >= cfg.cooldown:
                last = end
                alerts.append(
                    signal(
                        current,
                        k,
                        "persistent practical shift outside frozen control band",
                        "Check complexity and task volumes before interpreting the shift."
                        if k == "mix"
                        else "Inspect affected tasks and stratify by complexity before changing policy.",
                        "high"
                        if k in ("critical", "accuracy", "compliance")
                        else "review",
                        baseline=center,
                        current=value,
                        difference=delta,
                        direction="increase" if delta > 0 else "decrease",
                        period=window[-1]["period"],
                        baseline_n=len(base),
                        baseline_ids=[r.id for r in base],
                        independent_units=len(set(ids.values())),
                        limits=[low, high] if sigma else None,
                        threshold=cfg.threshold(k),
                        streak=streak,
                        practical_significance=True,
                        limitations="Screening only. Zero historical variance uses practical threshold only. Serial dependence and changing mix can produce false alerts.",
                    )
                )
    for metric in ("latency", "score"):
        values = list(grouped(base, metric, base_clusters).values())
        for group in periods[cfg.baseline :]:
            peers = [v for r in group if (v := r.value(metric)) is not None]
            for r in group:
                value = r.value(metric)
                if value is None:
                    continue
                detail = robust(values, value, cfg)
                if (
                    detail
                    and (len(peers) < cfg.minimum or robust(peers, value, cfg))
                    and (
                        (metric == "score" and detail["difference"] < 0)
                        or (metric == "latency" and detail["difference"] > 0)
                    )
                ):
                    anomalies.append(
                        signal(
                            [r],
                            metric,
                            "MAD and IQR",
                            "Inspect the trace and neighboring cases. Check for a broader mix shift.",
                            "review",
                            period=str(bucket(r, cfg)),
                            practical_significance=abs(detail["difference"])
                            >= cfg.threshold(metric),
                            **detail,
                        )
                    )
    return result
