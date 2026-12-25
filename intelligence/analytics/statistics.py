"""Inference over independent connected components of tasks, cases and graph runs."""

from collections import defaultdict
from math import isfinite, sqrt
from statistics import NormalDist, mean
from typing import Any

import numpy as np
from scipy import stats

from .models import BINARY, METRICS, Observation, Policy, Report, signal


def wilson(hits: int, n: int, confidence: float = 0.95) -> list[float] | None:
    if not 0 <= hits <= n:
        raise ValueError("invalid count")
    if not n:
        return None
    z = NormalDist().inv_cdf((1 + confidence) / 2)
    p = hits / n
    center = p + z * z / (2 * n)
    radius = z * sqrt((p * (1 - p) + z * z / (4 * n)) / n)
    return [
        max(0, (center - radius) / (1 + z * z / n)),
        min(1, (center + radius) / (1 + z * z / n)),
    ]


def holm(values: list[float | None]) -> list[float | None]:
    ordered = sorted((x, i) for i, x in enumerate(values) if x is not None)
    out: list[float | None] = [None] * len(values)
    last = 0.0
    for rank, (p, i) in enumerate(ordered):
        if not 0 <= p <= 1:
            raise ValueError("invalid p")
        last = max(last, min(1.0, p * (len(ordered) - rank)))
        out[i] = last
    return out


def components(rows: list[Observation]) -> dict[str, str]:
    parent: dict[str, str] = {}

    def root(x: str) -> str:
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for r in rows:
        keys = ["case/" + c for c in r.cases]
        if r.workflow:
            keys.append("workflow/" + r.workflow)
        for k in keys:
            parent[root(k)] = root("task/" + r.task)
    return {r.id: root("task/" + r.task) for r in rows}


def describe(x: list[float]) -> Report:
    if not x:
        return {"n": 0, "mean": None}
    q = np.percentile(x, [5, 25, 50, 75, 95, 99]).tolist()
    return {
        "n": len(x),
        "mean": mean(x),
        "median": q[2],
        "variance": float(np.var(x, ddof=1)) if len(x) > 1 else None,
        "sd": float(np.std(x, ddof=1)) if len(x) > 1 else None,
        "iqr": q[3] - q[1],
        "percentiles": dict(
            zip(("p05", "p25", "p50", "p75", "p95", "p99"), q, strict=True)
        ),
        "min": min(x),
        "max": max(x),
    }


def bootstrap(
    x: list[float], cfg: Policy, y: list[float] | None = None
) -> list[float] | None:
    """Percentile CI for mean x, or difference of independent means x-y."""
    if len(x) < cfg.minimum or (y is not None and len(y) < cfg.minimum):
        return None
    rng = np.random.default_rng(cfg.seed)

    def sample(v: list[float]) -> Any:
        return np.concatenate(
            [
                rng.choice(v, size=(min(64, cfg.draws - i), len(v))).mean(axis=1)
                for i in range(0, cfg.draws, 64)
            ]
        )

    draws = sample(x)
    if y is not None:
        draws -= sample(y)
    if np.ptp(draws) == 0:
        return None
    a = (1 - cfg.confidence) / 2
    return [float(v) for v in np.quantile(draws, [a, 1 - a])]


def mcnemar(losses: int, gains: int) -> float | None:
    return (
        float(stats.binomtest(gains, losses + gains, 0.5).pvalue)
        if losses + gains
        else None
    )


def grouped(
    rows: list[Observation], metric: str, ids: dict[str, str]
) -> dict[str, float]:
    groups: dict[str, list[float]] = defaultdict(list)
    for r in rows:
        v = r.value(metric)
        if v is not None:
            groups[ids[r.id]].append(v)
    return {key: mean(vals) for key, vals in groups.items()}


def verify(rows: list[Observation]) -> None:
    if not rows or len({r.compatibility for r in rows}) != 1:
        raise ValueError(
            "empty or incompatible population, rubric, mode, level or partition"
        )
    by_role: dict[str, set[tuple[object, ...]]] = defaultdict(set)
    for r in rows:
        by_role[r.role].add(r.configuration_key)
    if (
        any(len(v) > 1 for v in by_role.values())
        or len({(r.provider, r.model, r.index, bool(r.workflow)) for r in rows}) > 1
    ):
        raise ValueError("stratify configurations before analysis")


def inference(
    a: list[Observation], b: list[Observation], metric: str, cfg: Policy, paired: bool
) -> Report:
    available = [
        [r for r in cohort if r.value(metric) is not None] for cohort in (a, b)
    ]
    left, right = available
    if paired:
        common = {r.task for r in left} & {r.task for r in right}
        left = [r for r in left if r.task in common]
        right = [r for r in right if r.task in common]
    ids = components(a + b)
    x, y = grouped(left, metric, ids), grouped(right, metric, ids)
    if not paired and x.keys() & y.keys():
        raise ValueError("overlap violates independence")
    first = list(x.values())
    second = [y[k] for k in x] if paired else list(y.values())
    before = mean(first) if first else None
    after = mean(second) if second else None
    delta = after - before if after is not None and before is not None else None
    row: Report = {
        "metric": metric,
        "baseline": before,
        "comparison": after,
        "difference": delta,
        "absolute_magnitude": abs(delta) if delta is not None else None,
        "relative_difference": delta / before if before and delta is not None else None,
        "effect_size": delta,
        "effect_units": "risk difference"
        if metric in BINARY
        else "milliseconds"
        if metric == "latency"
        else "score points",
        "eligible_rows": [len(a), len(b)],
        "included_rows": [len(left), len(right)],
        "excluded": [len(a) - len(left), len(b) - len(right)],
        "independent_units": [len(x), len(y)],
        "confidence": cfg.confidence,
        "ci": None,
        "raw_p": None,
        "adjusted_p": None,
        "method": None,
        "threshold": cfg.threshold(metric),
        "practical": None if delta is None else abs(delta) >= cfg.threshold(metric),
        "status": "insufficient_data",
    }
    if min(len(x), len(y)) < cfg.minimum:
        return row
    if not paired and len(set(first + second)) == 1:
        row.update(status="not_applicable", reason="constant cohorts")
        return row
    if paired:
        diff = [v - u for u, v in zip(first, second, strict=True)]
        row["ci"] = bootstrap(diff, cfg)
        if metric in BINARY and len(x) == len(left) == len(right):
            row.update(
                method="exact McNemar", raw_p=mcnemar(diff.count(-1), diff.count(1))
            )
        elif len(set(diff)) > 1 and sum(d != 0 for d in diff) >= cfg.minimum:
            row.update(
                method="paired Wilcoxon signed rank",
                raw_p=float(
                    stats.wilcoxon(diff, method="approx", zero_method="wilcox").pvalue
                ),
            )
        else:
            row.update(
                status="not_applicable",
                reason="constant paired differences or too few nonzero pairs",
            )
    else:
        row["ci"] = bootstrap(second, cfg, first)
        if metric in BINARY and len(x) == len(left) and len(y) == len(right):
            row.update(
                method="Fisher exact",
                raw_p=float(
                    stats.fisher_exact(
                        [[v.count(1), v.count(0)] for v in (first, second)]
                    ).pvalue
                ),
            )
        elif len(set(first)) > 1 or len(set(second)) > 1:
            row.update(
                method="Welch t",
                raw_p=float(stats.ttest_ind(first, second, equal_var=False).pvalue),
            )
    if row["raw_p"] is None or not isfinite(row["raw_p"]):
        row.update(
            raw_p=None,
            status="not_applicable",
            reason="no variation or discordant units",
        )
    else:
        row["status"] = "tested"
    return row


def compare(
    a: list[Observation], b: list[Observation], cfg: Policy, paired: bool = True
) -> Report:
    verify(a)
    verify(b)
    if a[0].compatibility != b[0].compatibility or {r.role for r in a} != {
        r.role for r in b
    }:
        raise ValueError("incompatible comparisons")
    for group in (a, b):
        if len({r.task for r in group}) != len(group):
            raise ValueError("select one observation per task per arm")
    identities = {r.task: (r.role, r.cases) for r in a}
    if any(r.task in identities and identities[r.task] != (r.role, r.cases) for r in b):
        raise ValueError("inconsistent task identity")
    if not paired:
        ids = components(a + b)
        if {ids[r.id] for r in a} & {ids[r.id] for r in b}:
            raise ValueError("overlap violates independence")
    rows = [inference(a, b, k, cfg, paired) for k in METRICS]
    rows.append(distribution_test(a, b, cfg, paired))
    for r, p in zip(rows, holm([x["raw_p"] for x in rows]), strict=True):
        r["adjusted_p"] = p
        sig = p is not None and p <= 1 - cfg.confidence
        r["significant"] = sig if p is not None else None
        r["interpretation"] = (
            (
                "measured difference"
                if r["practical"]
                else "statistically detectable but below threshold"
            )
            if sig
            else (
                "meaningful magnitude requiring more evidence"
                if r["practical"]
                else "inconclusive"
            )
        )
    findings = []
    for metric in rows:
        if metric["practical"] or metric["significant"]:
            contributors = [
                r
                for r in a + b
                if r.value(
                    "score"
                    if metric["metric"] == "score_distribution"
                    else metric["metric"]
                )
                is not None
            ]
            if paired:
                counts: dict[str, int] = defaultdict(int)
                for item in contributors:
                    counts[item.task] += 1
                contributors = [r for r in contributors if counts[r.task] == 2]
            findings.append(
                signal(
                    contributors,
                    metric["metric"],
                    metric["method"] or metric["status"],
                    "Replicate with more independent cases before drawing conclusions."
                    if not metric["significant"]
                    else "Examine workload, configuration and execution conditions before attributing the contrast.",
                    "review" if metric["practical"] else "information",
                    baseline=metric["baseline"],
                    current=metric["comparison"],
                    difference=metric["difference"],
                    confidence=cfg.confidence,
                    interval=metric["ci"],
                    independent_units=metric["independent_units"],
                    adjusted_p=metric["adjusted_p"],
                    statistical_significance=metric["significant"],
                    practical_significance=metric["practical"],
                )
            )
    return {
        "findings": findings,
        "paired": paired,
        "same_configuration": {r.configuration_key for r in a}
        == {r.configuration_key for r in b},
        "mode": a[0].mode,
        "recommendation": "Review observed differences under controlled, repeated conditions. Increase independent sample size before drawing model conclusions."
        if a[0].mode != "live"
        else "Check practical thresholds, matching, case mix and deployment conditions before drawing conclusions.",
        "matching": "Exact task IDs or identical workflow task sets, complete pairs only"
        if paired
        else "Disjoint cases and workflows, nonmissing observations",
        "assumptions": "Independent connected components. Wilcoxon assumes symmetric paired differences. Welch targets independent means.",
        "limitations": "Equal cluster weights. Percentile intervals are marginal. Holm applies to tested metrics. Synthetic contrasts establish neither model superiority nor causation.",
        "metrics": rows,
    }


def distribution_test(
    a: list[Observation], b: list[Observation], cfg: Policy, paired: bool
) -> Report:
    """Two-sided permutation test on the difference in score CDFs at cluster level."""
    left = [r for r in a if r.value("score") is not None]
    right = [r for r in b if r.value("score") is not None]
    ids = components(a + b)
    if paired:
        keep = {r.task for r in left} & {r.task for r in right}
        left = [r for r in left if r.task in keep]
        right = [r for r in right if r.task in keep]
    x, y = grouped(left, "score", ids), grouped(right, "score", ids)
    size = min(len(x), len(y))
    result: Report = {
        "metric": "score_distribution",
        "method": "paired cluster swaps"
        if paired
        else "independent cluster permutation",
        "status": "insufficient_data",
        "confidence": cfg.confidence,
        "ci": None,
        "baseline": None,
        "comparison": None,
        "difference": None,
        "absolute_magnitude": None,
        "relative_difference": None,
        "effect_size": None,
        "effect_units": "maximum CDF gap",
        "threshold": cfg.rate_change,
        "practical": None,
        "raw_p": None,
        "adjusted_p": None,
        "independent_units": [len(x), len(y)],
        "eligible_rows": [len(a), len(b)],
        "included_rows": [len(left), len(right)],
        "excluded": [len(a) - len(left), len(b) - len(right)],
    }
    if size == 0:
        return result
    u = np.array(list(x.values()))
    v = np.array([y[k] for k in x] if paired else list(y.values()))
    merged = np.concatenate((u, v))
    grid = np.unique(merged)

    def distance(p: Any, q: Any) -> float:
        return float(
            np.max(
                np.abs(
                    np.searchsorted(np.sort(p), grid, side="right") / len(p)
                    - np.searchsorted(np.sort(q), grid, side="right") / len(q)
                )
            )
        )

    d = distance(u, v)
    # CDF distance has no signed direction or relative baseline.
    result.update(
        baseline=float(np.median(u)),
        comparison=float(np.median(v)),
        difference=float(np.median(v) - np.median(u)),
        absolute_magnitude=abs(float(np.median(v) - np.median(u))),
        relative_difference=float(np.median(v) / np.median(u) - 1)
        if np.median(u)
        else None,
        effect_size=d,
        practical=d >= cfg.rate_change,
        location="median",
        ci_target="CDF gap, descriptive percentile bootstrap",
    )
    if size < cfg.minimum:
        return result
    if len(grid) == 1 or paired and np.array_equal(u, v):
        result["status"] = "not_applicable"
        return result
    rng = np.random.default_rng(cfg.seed)
    count = 0
    draws = []
    for _ in range(cfg.draws):
        ix = rng.integers(len(u), size=len(u))
        iy = ix if paired else rng.integers(len(v), size=len(v))
        draws.append(distance(u[ix], v[iy]))
        if paired:
            flip = rng.random(len(u)) < 0.5
            simulated = distance(np.where(flip, u, v), np.where(flip, v, u))
        else:
            perm = rng.permutation(merged)
            simulated = distance(perm[: len(u)], perm[len(u) :])
        count += int(simulated >= d - 1e-12)
    tail = (1 - cfg.confidence) / 2
    result.update(
        status="tested",
        raw_p=(count + 1) / (cfg.draws + 1),
        ci=np.quantile(draws, [tail, 1 - tail]).tolist()
        if len(set(draws)) > 1
        else None,
    )
    return result
