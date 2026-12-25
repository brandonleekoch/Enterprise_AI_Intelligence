"""One cost-bearing row per execution. Workflow summaries never enter additive totals."""

from collections import defaultdict
from decimal import ROUND_DOWN
from decimal import Decimal as D
from pathlib import Path
from statistics import mean
from uuid import UUID

import numpy as np

from intelligence.analytics.models import Observation, Policy, Report
from intelligence.analytics.source import load
from intelligence.analytics.statistics import bootstrap, components, verify
from intelligence.evaluation.score import Card

from .forecast import economics, ratio
from .model import Book


def allocate(amount: D, weights: list[int]) -> list[D]:
    if not weights or min(weights) < 0 or amount < 0:
        raise ValueError("invalid allocation")
    if not sum(weights):
        weights = [1] * len(weights)
    result = [
        (amount * w / sum(weights)).quantize(D(".0000000001"), rounding=ROUND_DOWN)
        for w in weights
    ]
    result[weights.index(max(weights))] += amount - sum(result)
    return result


def money(value: D) -> D:
    return value.quantize(D(".0000000001"))


def total(values: list[D | None]) -> D | None:
    return None if None in values else sum((x for x in values if x is not None), D(0))


def charge(price: D | None, units: D | int | None) -> D | None:
    if units == 0 or price == 0:
        return D(0)
    if units is None or price is None:
        return None
    return money(units * price)


def entry(r: Observation, f: Report, book: Book, parent: Card | None) -> Report:
    c: Card = f["card"]
    p = book.price(r.provider, r.model, r.event.date())
    u = f["usage"]
    known = c.tokens is not None
    if known and u.input_tokens + u.output_tokens != c.tokens:
        raise ValueError("token mismatch")
    recorded = c.cost_basis == "configured" and c.micro_usd is not None
    inference = total(
        [
            charge(p.input_million, D(u.input_tokens) / 1000000 if known else None),
            charge(p.output_million, D(u.output_tokens) / 1000000 if known else None),
        ]
    )
    if recorded and c.micro_usd is not None:
        inference = D(c.micro_usd) / 1000000
    if c.retries or (not known and c.attempts):
        inference = None
    if not c.attempts:
        inference = D(0)
    verified = (
        c.status == "pass"
        and not c.critical
        and c.checks.get("completed") is True
        and c.checks.get("accuracy") is True
    )
    productive = verified and (
        parent is None
        or (
            parent.status == "pass"
            and not parent.critical
            and parent.checks.get("accuracy") is True
        )
    )
    review = f["escalated"] or c.human_review
    manual = D(f["manual"]) + r.rework
    rate = D(f["rate_cents"]) / 6000
    minutes = {
        "oversight": book.oversight_minutes,
        "review": book.review_minutes if review else D(0),
        "fallback": D(0) if productive else manual,
        "correction": D(0) if productive else book.correction_minutes,
    }
    human = sum(minutes.values(), D(0))
    rag = int(r.index is not None)
    costs: dict[str, D | None] = dict(
        inference=inference,
        requests=charge(p.request, c.attempts - c.retries),
        retry_requests=charge(p.request, c.retries),
        compute=charge(p.compute_second, D(c.latency_ms) / 1000),
        embedding=charge(p.embedding_query, rag),
        retrieval=charge(p.retrieval, rag),
        network=charge(p.network_gb, book.network_gb.get(str(c.subject))),
        **{k: money(v * rate) for k, v in minutes.items()},
    )
    return {
        "evaluation": r.id,
        "run": str(c.subject),
        "task": r.task,
        "agent": r.role,
        "version": r.version,
        "workflow": r.workflow or "standalone",
        "process": parent.agent.name if parent else r.role,
        "department": r.department,
        "provider": r.provider,
        "model": r.model,
        "mode": r.mode,
        "configuration": r.configuration,
        "index": r.index,
        "month": r.event.strftime("%Y-%m"),
        "date": r.event.date(),
        "complexity": r.complexity,
        "tariff_start": p.start if p in book.tariffs else None,
        "recorded_micro_usd": c.micro_usd,
        "cost_basis": c.cost_basis,
        "inference_basis": "unavailable"
        if inference is None
        else "recorded estimate"
        if recorded
        else "simulated"
        if r.mode == "simulated"
        else "estimated",
        "requests": c.attempts,
        "retries": c.retries,
        "input_tokens": u.input_tokens if known else None,
        "output_tokens": u.output_tokens if known else None,
        "latency_ms": c.latency_ms,
        "verified": verified,
        "productive": productive,
        "completed": c.checks.get("completed"),
        "failed": c.checks.get("execution_failed"),
        "exception": productive
        and c.counts.get("tp", 0) > 0
        and not c.checks.get("abstained"),
        "critical": c.critical,
        "status": c.status,
        "manual_minutes": manual,
        "manual_rework": r.rework,
        "hourly_cents": f["rate_cents"],
        "minutes": minutes,
        "human_minutes": human,
        "recovered_minutes": manual - human,
        "capacity_value": money(manual * rate)
        - sum(money(v * rate) for v in minutes.values()),
        "manual_value": money(manual * rate),
        "components": costs,
    }


def summarize(rows: list[Report], book: Book) -> Report:
    n = len(rows)

    def count(k: str) -> int:
        return sum(r[k] is True for r in rows)

    def add(k: str) -> D:
        return sum((D(r[k]) for r in rows), D(0))

    variable = total([r["variable"] for r in rows])
    fixed, capital = add("allocated_fixed"), add("allocated_initial")
    loaded = None if variable is None else variable + fixed + capital

    def unit(q: int) -> D | None:
        return ratio(variable, D(q)) if variable is not None else None

    hours = add("recovered_minutes") / 60
    components_cost = {
        k: total([r["components"][k] for r in rows]) for k in rows[0]["components"]
    }
    failures = [r for r in rows if r["failed"]]
    errors = sum(r["status"] == "fail" for r in rows)
    return {
        "attempted": n,
        "completed": count("completed"),
        "verified": count("verified"),
        "productive": count("productive"),
        "resolved_exceptions": count("exception"),
        "quality_adjusted_rate": D(count("productive")) / n,
        "critical": [r["evaluation"] for r in rows if r["critical"]],
        "requests": add("requests"),
        "retries": add("retries"),
        "input_tokens": total([r["input_tokens"] for r in rows]),
        "output_tokens": total([r["output_tokens"] for r in rows]),
        "components": components_cost,
        "variable": variable,
        "allocated_fixed": fixed,
        "allocated_initial": capital,
        "tco": loaded,
        "cost_per_attempt": unit(n),
        "cost_per_completion": unit(count("completed")),
        "cost_per_verified": unit(count("verified")),
        "cost_per_productive": unit(count("productive")),
        "cost_per_resolution": unit(count("exception")),
        "failed_execution_cost": total([r["variable"] for r in failures]),
        "estimated_exposure": charge(book.exposure_per_error, errors)
        if book.exposure_per_error is not None
        else None,
        "manual_cost_reference": add("manual_value"),
        "manual_minutes": add("manual_minutes"),
        "human_minutes": add("human_minutes"),
        "machine_ms": add("latency_ms"),
        "net_hours": hours,
        "annual_fte_equivalent": hours / book.fte_hours,
        "productive_per_human_hour": ratio(
            D(count("productive") * 60), add("human_minutes")
        ),
        "time_reduction": ratio(add("recovered_minutes"), add("manual_minutes")),
        "capacity_value": add("capacity_value"),
        "potential_labor_cost_avoidance": max(D(0), add("capacity_value")),
        "direct_machine": total(
            [
                v
                for k, v in components_cost.items()
                if k
                not in (
                    "fallback",
                    "oversight",
                    "review",
                    "correction",
                    "workflow_review",
                )
            ]
        ),
        "estimated_rework": components_cost["correction"],
        "economics": economics(add("manual_value"), variable + fixed, capital)
        if variable is not None
        else None,
    }


def intervals(rows: list[Report], agents: list[Observation]) -> Report:
    clusters = components(agents)
    out: Report = {}
    for key in (
        "manual_minutes",
        "latency_ms",
        "recovered_minutes",
        "variable",
        "recorded_micro_usd",
    ):
        groups: dict[str, list[float]] = defaultdict(list)
        for row in rows:
            if row[key] is not None:
                groups[clusters[row["evaluation"]]].append(float(row[key]))
        values = [mean(g) for g in groups.values()]
        out[key] = {
            "groups": len(values),
            "mean": mean(values) if values else None,
            "ci95": bootstrap(values, Policy()),
            "basis": "conditional on assumptions"
            if key in ("variable", "recovered_minutes")
            else "recorded synthetic",
        }
    # Resample entire case/workflow components, retaining within-group volume.
    cfg = Policy()
    grouped: dict[str, list[Report]] = defaultdict(list)
    for row in rows:
        grouped[clusters[row["evaluation"]]].append(row)
    bounds = None
    if len(grouped) >= cfg.minimum and all(r["variable"] is not None for r in rows):
        amounts = np.array(
            [
                [
                    float(sum(r["variable"] for r in group)),
                    sum(r["productive"] for r in group),
                ]
                for group in grouped.values()
            ]
        )
        rng = np.random.default_rng(cfg.seed)
        draws = []
        for _ in range(cfg.draws):
            cost, success = amounts[rng.integers(len(amounts), size=len(amounts))].sum(
                axis=0
            )
            if not success:
                break
            draws.append(float(cost / success))
        if len(draws) == cfg.draws and max(draws) > min(draws):
            bounds = np.quantile(draws, [0.025, 0.975]).tolist()
    out["cost_per_productive"] = {
        "groups": len(grouped),
        "ci95": bounds,
        "basis": "conditional on assumptions",
    }
    return out


def analyze(store: Path, key: UUID, book: Book) -> Report:
    facts: Report = {}
    info, obs = load(store, key, financial=facts)
    agents = [r for r in obs if r.level == "agent"]
    verify(agents)
    parents = {r.workflow: facts[r.id]["card"] for r in obs if r.level == "workflow"}
    rows = [entry(r, facts[r.id], book, parents.get(r.workflow)) for r in agents]
    if len({r["task"] for r in rows}) != len(rows):
        raise ValueError("repeated manual baseline")
    workflows: Report = {}
    for wid, parent in parents.items():
        children = [r for r in rows if r["workflow"] == wid]
        if not children or {r["evaluation"] for r in children} != {
            str(v) for v in parent.children
        }:
            raise ValueError("unreconciled children")
        pr = next(r for r in obs if r.id == str(parent.evaluation_id))
        price = book.price(pr.provider, pr.model, pr.event.date())
        extra = parent.attempts - sum(r["requests"] for r in children)
        fee = price.orchestration
        if (
            extra
            or parent.tokens is None
            or parent.tokens
            != sum(
                (r["input_tokens"] or 0) + (r["output_tokens"] or 0) for r in children
            )
        ):
            fee = None
        review = parent.counts["interruptions"] * book.review_minutes
        shares = (
            allocate(fee, [1] * len(children))
            if fee is not None
            else [None] * len(children)
        )
        for child, share, minutes in zip(
            children, shares, allocate(review, [1] * len(children)), strict=True
        ):
            child["components"]["orchestration"] = share
            child["minutes"]["workflow_review"] = minutes
            child["human_minutes"] += minutes
            child["recovered_minutes"] -= minutes
            cost = money(minutes * child["hourly_cents"] / 6000)
            child["capacity_value"] -= cost
            child["components"]["workflow_review"] = cost
        workflows[str(wid)] = {
            "evaluation": pr.id,
            "status": pr.status,
            "verified": parent.status == "pass"
            and not parent.critical
            and parent.checks.get("accuracy") is True
            and all(x["productive"] for x in children),
            "critical": pr.gates,
            "requests": parent.attempts,
            "additional_requests": extra,
            "latency_ms": parent.latency_ms,
            "skipped": parent.counts["skipped"],
            "review_minutes": review,
        }

    def distribute(group: list[Report], field: str, amount: D) -> None:
        weights = [
            {"equal": 1, "latency": r["latency_ms"], "requests": r["requests"]}[
                book.allocation
            ]
            for r in group
        ]
        for r, v in zip(group, allocate(amount, weights), strict=True):
            r[field] = v

    distribute(rows, "allocated_initial", book.initial.total())
    for month in sorted({r["month"] for r in rows}):
        distribute(
            [r for r in rows if r["month"] == month],
            "allocated_fixed",
            book.monthly.total(),
        )
    for row in rows:
        row["variable"] = total(list(row["components"].values()))
        row["unavailable"] = [k for k, v in row["components"].items() if v is None]
        row["year"] = row["month"][:4]
    groups: Report = {}
    for field in (
        "agent",
        "version",
        "workflow",
        "process",
        "department",
        "provider",
        "model",
        "configuration",
        "date",
        "month",
        "year",
        "complexity",
    ):
        parts: dict[str, list[Report]] = defaultdict(list)
        for row in rows:
            parts[str(row[field])].append(row)
        groups[field] = {k: summarize(v, book) for k, v in parts.items()}
    summary = summarize(rows, book)
    summary["workflow_count"] = len(workflows)
    approved = sum(w["verified"] for w in workflows.values())
    summary["verified_workflows"] = approved
    summary["cost_per_verified_workflow"] = (
        ratio(summary["variable"], D(approved))
        if summary["variable"] is not None
        else None
    )
    summary["workflow_critical"] = [
        w["evaluation"] for w in workflows.values() if w["critical"]
    ]
    for parts in groups.values():
        if total([part["tco"] for part in parts.values()]) != summary["tco"]:
            raise ValueError("unreconciled cost")
    if summary["tco"] is not None and summary["tco"] != summary[
        "variable"
    ] + book.initial.total() + book.monthly.total() * len(groups["month"]):
        raise ValueError("overhead allocation mismatch")
    signals = []
    for row in rows:
        actions = []
        costs = row["components"]
        if row["critical"] or workflows.get(row["workflow"], {}).get("critical"):
            actions.append("Block expansion pending critical review")
        if row["unavailable"]:
            actions.append("Complete missing metering and pricing")
        if row["retries"]:
            actions.append("Inspect retry consumption and unreported usage")
        if row["capacity_value"] <= 0 or (
            row["variable"] is not None and row["variable"] >= row["manual_value"]
        ):
            actions.append("Reassess fallback and marginal cost before investing")
        if costs["review"] > row["manual_value"] / 4:
            actions.append("Review escalation workload")
        if costs["inference"] and costs["inference"] > row["manual_value"] / 4:
            actions.append("Test lower inference consumption")
        if row["workflow"] != "standalone" and not row["productive"]:
            actions.append("Trace workflow dependency costs and manual fallback")
        if not actions and row["productive"] and row["capacity_value"] > 0:
            actions.append("Validate capacity opportunity on additional matched tasks")
        signals.append(
            {
                "evaluation": row["evaluation"],
                "pricing": book.version,
                "actions": actions,
            }
        )
    return {
        "benchmark": info,
        "ledger": rows,
        "workflows": workflows,
        "enterprise": summary,
        "attribution": groups,
        "uncertainty": intervals(rows, agents),
        "recommendations": signals,
        "portfolio_review": "Resolve critical gates before considering expansion"
        if summary["critical"] or summary["workflow_critical"]
        else "Collect missing usage"
        if summary["tco"] is None
        else "Revisit scale and fixed costs before investing"
        if summary["economics"]["net"] <= 0
        else "Test capacity realization independently",
        "documented_cash": book.documented_cash,
    }


def compare_reports(a: Report, b: Report) -> Report:
    for field in ("manifest", "rubric", "partition"):
        if a["benchmark"][field] != b["benchmark"][field]:
            raise ValueError("incompatible benchmarks")
    if [(x["task"], x["mode"]) for x in a["ledger"]] != [
        (x["task"], x["mode"]) for x in b["ledger"]
    ]:
        raise ValueError("unmatched tasks or modes")
    x, y = a["enterprise"], b["enterprise"]
    delta: Report = {
        k: y[k] - x[k] if None not in (x[k], y[k]) else None
        for k in (
            "cost_per_productive",
            "cost_per_verified",
            "quality_adjusted_rate",
            "net_hours",
            "machine_ms",
        )
    }
    return {
        "baseline": a,
        "comparison": b,
        "difference": delta,
        "recommendation": "Test retrieval or coordination overhead with matched controls"
        if delta["quality_adjusted_rate"] <= 0 and delta["machine_ms"] > 0
        else "Repeat under controlled conditions",
    }
