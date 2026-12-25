"""Descriptive rates count tasks. Uncertainty accounts for dependence separately."""

from collections import Counter, defaultdict
from statistics import mean

from scipy import stats

from intelligence.evaluation.report import fraction

from .models import BINARY, Observation, Policy, Report, signal
from .statistics import bootstrap, components, describe, grouped, verify, wilson


def rates(rows: list[Observation], cfg: Policy) -> Report:
    results: Report = {}
    ids = components(rows)
    for metric in BINARY:
        valid = [v for r in rows if (v := r.value(metric)) is not None]
        count = int(sum(valid))
        clusters = list(grouped(rows, metric, ids).values())
        independent = len(valid) == len(clusters)
        interval = (
            wilson(count, len(valid), cfg.confidence)
            if independent
            else bootstrap(clusters, cfg)
        )
        results[metric] = {
            **fraction(count, len(valid)),
            "independent_units": len(clusters),
            "ci": interval,
            "method": "Wilson" if independent else "cluster mean percentile bootstrap",
            "ci_target": mean(clusters) if clusters else None,
        }
    return results


def profile(
    rows: list[Observation], cfg: Policy, eligible: int | None = None
) -> Report:
    verify(rows)
    tasks = {r.task: r for r in sorted(rows, key=lambda r: (r.event, r.id))}
    sample = list(tasks.values())
    ids = components(sample)
    tp, fp, fn = [sum(r.counts.get(k, 0) for r in sample) for k in ("tp", "fp", "fn")]
    known = sum(r.status in ("pass", "fail") for r in sample)
    numerics = {}
    for key in ("score", "latency"):
        v = list(grouped(sample, key, ids).values())
        numerics[key] = {
            **describe(
                [observed for r in sample if (observed := r.value(key)) is not None]
            ),
            "cluster_mean": mean(v) if v else None,
            "cluster_mean_ci": bootstrap(v, cfg),
        }
    corr = None
    scored = [
        r
        for r in sample
        if r.value("score") is not None and r.value("latency") is not None
    ]
    x, y = [list(grouped(scored, name, ids).values()) for name in ("score", "latency")]
    if len(x) >= cfg.minimum and min(len(set(x)), len(set(y))) > 1:
        corr = float(stats.spearmanr(x, y).statistic)
    return {
        "observations": len(rows),
        "selection_missing": fraction(max(0, eligible - len(sample)), eligible)
        if eligible is not None
        else None,
        "incomplete": fraction(
            sum(r.status == "incomplete" for r in sample), len(sample)
        ),
        "unique_tasks": len(tasks),
        "clusters": len(set(ids.values())),
        "confidence": cfg.confidence,
        "rates": rates(sample, cfg),
        "precision": fraction(tp, tp + fp),
        "recall": fraction(tp, tp + fn),
        "f1": fraction(2 * tp, 2 * tp + fp + fn),
        "coverage": fraction(known, eligible if eligible is not None else len(sample)),
        "missing_score": fraction(
            sum(r.value("score") is None for r in sample), len(sample)
        ),
        "unverifiable": fraction(
            sum(r.status == "unverifiable" for r in sample), len(sample)
        ),
        "score_latency_spearman": corr,
        "distribution": numerics,
        "evaluations": [r.id for r in sample],
    }


def profiles(
    rows: list[Observation], cfg: Policy, by: str = "role", eligible: int | None = None
) -> Report:
    verify(rows)
    groups: dict[str, list[Observation]] = defaultdict(list)
    for r in rows:
        if by == "period":
            key = (r.event if cfg.clock == "event" else r.processed).strftime(
                {"day": "%Y-%m-%d", "month": "%Y-%m", "week": "%G-W%V"}[cfg.period]
            )
        else:
            key = getattr(r, by)
        groups[str(key)].append(r)
    return {
        "overall": profile(rows, cfg, eligible),
        "by": by,
        "groups": {k: profile(group, cfg) for k, group in sorted(groups.items())},
    }


def critical(rows: list[Observation]) -> list[Report]:
    return [
        signal(
            [r],
            "critical",
            "deterministic gate",
            "Review the named evidence and disposition with the responsible control owner before relying on this result.",
            "critical",
            gates=r.gates,
            task=r.task,
            workflow=r.workflow,
            baseline=None,
            current=1,
            direction="gate breached",
            practical_significance=True,
        )
        for r in rows
        if r.gates
    ]


def risk(
    rows: list[Observation], cfg: Policy, links: list[Report] | None = None
) -> Report:
    verify(rows)
    all_gates = critical(rows)
    rows = list(
        {r.task: r for r in sorted(rows, key=lambda r: (r.event, r.id))}.values()
    )
    errors: dict[str, list[Observation]] = defaultdict(list)
    exposure = Counter((r.role, r.complexity) for r in rows)
    affected: dict[tuple[str, int | None], list[Observation]] = defaultdict(list)
    for r in rows:
        if r.status in ("fail", "incomplete") or r.gates:
            category = (
                "critical compliance"
                if any("critical compliance" in g for g in r.gates)
                else "handoff"
                if any("handoff" in s for s in r.gates + r.reasons)
                else "other critical"
                if r.gates
                else "incomplete"
                if r.status == "incomplete"
                else "failed assessment"
            )
            errors[category].append(r)
            affected[r.role, r.complexity].append(r)
    total = sum(map(len, errors.values()))
    pareto = []
    running = 0
    for key, items in sorted(errors.items(), key=lambda t: (-len(t[1]), t[0])):
        running += len(items)
        pareto.append(
            {
                "category": key,
                "n": len(items),
                "cumulative_share": running / total,
                "ids": [r.id for r in items],
            }
        )
    priorities = []
    for (role, complexity), items in affected.items():
        n = exposure[role, complexity]
        gates = sum(bool(r.gates) for r in items)
        linked = {edge[k] for edge in links or [] for k in ("child", "parent")}
        propagated = [r for r in items if r.id in linked]
        weight = (len(items) + 3 * gates + len(propagated)) / n
        priorities.append(
            signal(
                items,
                "risk",
                "severity-weighted errors per exposed task",
                "Inspect paired approval and receipt findings."
                if role == "compliance"
                else "Inspect contributing child evaluations, evidence and handoff chronology.",
                "critical" if gates else "review",
                complexity=complexity,
                exposure=n,
                priority=weight,
                sparse=n < cfg.minimum,
                observed_failures=len(items),
                propagated=len(propagated),
                estimated_impact=None,
            )
        )
    groups: dict[str, list[Observation]] = defaultdict(list)
    for r in rows:
        groups[r.role].append(r)
    segments = [
        {
            "role": role,
            "exposure": len(group),
            "p95_ms": describe(
                [v for r in group if (v := r.value("latency")) is not None]
            )
            .get("percentiles", {})
            .get("p95"),
            "manual_rework_minutes": sum(r.rework for r in group),
            "compliance_exceptions": sum(r.value("compliance") == 0 for r in group),
            "sparse": len(group) < cfg.minimum,
        }
        for role, group in groups.items()
    ]
    return {
        "recurring_reasons": dict(
            Counter(
                reason for r in rows if r.status == "fail" for reason in set(r.reasons)
            )
        ),
        "critical": all_gates,
        "pareto": pareto,
        "segments": segments,
        "priorities": sorted(priorities, key=lambda r: -r["priority"]),
        "limitations": "Synthetic manual rework predates the run. No financial inference or attribution.",
    }


def propagation(rows: list[Observation]) -> list[Report]:
    parents = {r.workflow: r for r in rows if r.level == "workflow"}
    return [
        {
            "child": r.id,
            "parent": parents[r.workflow].id,
            "task": r.task,
            "workflow": r.workflow,
        }
        for r in rows
        if r.level == "agent"
        and r.gates
        and r.workflow in parents
        and any(r.task in g for g in parents[r.workflow].gates)
    ]
