"""Reviewer-only projection. Never send raw histories or accounting parameters to the desk."""

import argparse
from decimal import Decimal
from pathlib import Path
from uuid import UUID

from intelligence.agents.schema import fingerprint
from intelligence.analytics.models import Observation, Policy, Report
from intelligence.analytics.monitor import monitor
from intelligence.analytics.profile import profile
from intelligence.analytics.source import load
from intelligence.analytics.statistics import compare
from intelligence.executive.contracts import Catalog, Cell, Cohort, Kind, Source, Tool
from intelligence.finance.forecast import scenarios
from intelligence.finance.ledger import analyze, compare_reports
from intelligence.finance.model import Book, Scenario
from intelligence.retrieval.models import DEPT

from .control import Control, require
from .policy import now


def add(
    dest: list[Cell],
    source: Source,
    subject: str,
    tool: Tool,
    kind: Kind,
    n: int | None,
    **metrics: tuple[object, str],
) -> None:
    for name, (value, unit) in metrics.items():
        dest.append(
            Cell.model_validate(
                {
                    "source": source.report,
                    "subject": subject,
                    "tool": tool,
                    "kind": kind,
                    "metric": name,
                    "value": str(value) if isinstance(value, Decimal) else value,
                    "unit": unit,
                    "n": n,
                }
            )
        )


def describe(
    source: Source, role: str, rows: list[Observation], cost: Report | None
) -> list[Cell]:
    cfg = Policy()
    stats = profile(rows, cfg)
    trends = monitor(rows, cfg)
    out: list[Cell] = []
    n = len(rows)
    unit = "workflows" if cost is None else "tasks"
    add(
        out,
        source,
        role,
        "operations",
        "simulated execution",
        n,
        volume=(n, unit),
        mean_latency=(stats["distribution"]["latency"]["mean"], "ms"),
        p95_latency=(stats["distribution"]["latency"]["percentiles"]["p95"], "ms"),
    )
    for metric in (
        "completed",
        "failure",
        "accuracy",
        "evidence",
        "critical",
        "compliance",
        "abstention",
    ):
        rate = stats["rates"][metric]
        operational = metric in ("completed", "failure")
        add(
            out,
            source,
            role,
            "operations" if operational else "evaluation",
            "simulated execution" if operational else "independent evaluation",
            rate["denominator"],
            **{metric: (rate["value"], "ratio")},
        )
    score = stats["distribution"]["score"]
    add(
        out,
        source,
        role,
        "evaluation",
        "independent evaluation",
        score["n"],
        mean_score=(score["mean"], "points"),
    )
    add(
        out,
        source,
        role,
        "evaluation",
        "independent evaluation",
        n,
        critical_count=(sum(bool(r.gates) for r in rows), unit),
        coverage=(stats["coverage"]["value"], "ratio"),
        independent_groups=(stats["clusters"], "groups"),
    )
    add(
        out,
        source,
        role,
        "monitor",
        "statistical monitoring",
        n,
        trend_status=(trends["status"], "status"),
        sustained_changes=(
            sum("period" in a for a in trends["alerts"])
            if trends["status"] != "insufficient_data"
            else None,
            "signals",
        ),
    )
    if cost is not None:
        add(
            out,
            source,
            role,
            "finance",
            "modeled economics",
            n,
            operating_cost=(cost["variable"], "USD"),
            tco=(cost["tco"], "USD"),
            net_capacity=(cost["net_hours"], "hours"),
            capacity_value=(cost["capacity_value"], "USD"),
            productive=(cost["productive"], "tasks"),
            loaded_roi=((cost["economics"] or {}).get("loaded_roi"), "ratio"),
        )
        add(
            out,
            source,
            role,
            "finance",
            "modeled economics",
            cost["productive"],
            cost_per_productive=(cost["cost_per_productive"], "USD"),
        )
    return out


def project(
    folder: Path, key: UUID, name: Cohort, book: Book, approved: Report
) -> tuple[Source, list[Cell], list[Observation], Report]:
    info, all_rows = load(folder, key)
    agents = [r for r in all_rows if r.level == "agent"]
    parents = [r for r in all_rows if r.level == "workflow"]
    require(
        len(agents) >= 3
        and len(agents) <= 120
        and all(r.mode == "simulated" and r.model == "ops-sim-v1" for r in all_rows),
        "unsupported_population",
    )
    require(
        (bool(parents), bool(info["index"]))
        == {
            "baseline": (False, False),
            "rag": (False, True),
            "coordinated": (True, True),
            "stress": (True, False),
        }[name],
        "wrong_configuration",
    )
    require(
        len({r.role for r in parents}) <= 1
        and len({r.task for r in agents}) == len(agents),
        "mixed_unit",
    )
    report = analyze(folder, key, book)
    # Confirm the same independently reviewed population and priced ledger.
    require(
        approved["evaluated"] == len(agents)
        and approved["economics"][str(key)]["capacity_value"]
        == str(report["enterprise"]["capacity_value"])
        and approved["economics"][str(key)]["loaded_roi"]
        == (
            str(report["enterprise"]["economics"]["loaded_roi"])
            if report["enterprise"]["economics"] is not None
            and report["enterprise"]["economics"]["loaded_roi"] is not None
            else None
        )
        and set(approved["critical"]) == {r.id for r in all_rows if r.gates}
        and approved["variable_usd"]
        == (
            str(report["enterprise"]["variable"])
            if report["enterprise"]["variable"] is not None
            else None
        ),
        "conflicting_reports",
    )
    first = min(r.event for r in all_rows)
    last = max(r.event for r in all_rows)
    version = f"syn-1 {agents[0].population[:12]} / rubric {agents[0].rubric[:12]} / analytics-1 / finance-1"
    workflow = parents[0].role if parents else "standalone"
    src = Source(
        report=fingerprint(
            [approved["assessment"], sorted(r.id for r in all_rows), name]
        ),
        benchmarks=(key,),
        configuration=f"{name} / {workflow} / ops-sim-v1",
        version=version,
        period=f"{first.date()}..{last.date()}",
        as_of=max(r.processed for r in all_rows),
        assumptions="Synthetic development, simulated inference. Approved USD book "
        + approved["pricing"][:12]
        + ". Full cohort overhead and manual fallback for failed workflows.",
        limitation="Descriptive sample. Capacity is modeled labor time. No payroll or causal inference. Parent workflows are separate units.",
    )
    cells = describe(src, "portfolio", agents, report["enterprise"])
    for role in DEPT:
        cohort = [r for r in agents if r.role == role]
        if len(cohort) >= 3:
            cells.extend(
                describe(src, role, cohort, report["attribution"]["agent"][role])
            )
    if len(parents) >= 3:
        cells.extend(describe(src, workflow + " workflows", parents, None))
    return src, cells, agents, report


def publish(
    control: Control,
    actor: str,
    folder: Path,
    selection: dict[Cohort, UUID],
    book: Book,
) -> str:
    pricing = fingerprint(book.model_dump(mode="json"))
    with control._tx(actor, "publish") as t:
        require(selection and t.state["pricing"] == pricing, "unapproved_pricing")
        sources: dict[str, Source] = {}
        cells: dict[str, tuple[Cell, ...]] = {}
        runs = {}
        for name, key in selection.items():
            candidates = [
                r
                for r in t.state["reports"].values()
                if r["benchmarks"] == [str(key)] and r["pricing"] == pricing
            ]
            require(candidates, "unassessed")
            approved = candidates[-1]
            source, values, agents, cost = project(folder, key, name, book, approved)
            require(
                all(
                    r.id
                    in t.state["agents"][r.role]["assessments"].get(
                        approved["assessment"], []
                    )
                    for r in agents
                ),
                "unreviewed_cards",
            )
            sources[source.report] = source
            cells[name] = tuple(values)
            runs[name] = (source, agents, cost)
        for left, right in (
            ("baseline", "rag"),
            ("rag", "coordinated"),
            ("baseline", "coordinated"),
        ):
            if left not in runs or right not in runs:
                continue
            a, x, u = runs[left]
            b, y, v = runs[right]
            if x[0].compatibility != y[0].compatibility or {r.task for r in x} != {
                r.task for r in y
            }:
                continue
            differences = compare_reports(u, v)["difference"]
            metrics = compare(x, y, Policy())["metrics"]
            paired = Source(
                report=fingerprint([a.report, b.report, "matched-1"]),
                benchmarks=a.benchmarks + b.benchmarks,
                configuration=f"{left} to {right}",
                version=a.version,
                period=a.period + " vs " + b.period,
                as_of=min(a.as_of, b.as_of),
                assumptions="Same task IDs. Equal connected-group weights for score and latency. Cost uses the whole matched ledger.",
                limitation="Comparison minus first arm. Shared cases reduce support. No causal or live-model inference.",
            )
            sources[paired.report] = paired
            pair: list[Cell] = []
            for row in metrics:
                if row["metric"] in ("latency", "score", "accuracy"):
                    add(
                        pair,
                        paired,
                        paired.configuration,
                        "comparison",
                        "observational comparison",
                        row["independent_units"][0],
                        **{
                            row["metric"] + "_difference": (
                                row["difference"],
                                row["effect_units"],
                            ),
                            row["metric"] + "_test": (row["status"], "status"),
                        },
                    )
            add(
                pair,
                paired,
                paired.configuration,
                "comparison",
                "observational comparison",
                len(x),
                unit_cost_difference=(differences["cost_per_productive"], "USD"),
            )
            cells[left + "+" + right] = tuple(pair)
        cfg = Scenario()
        simulated = scenarios(cfg)
        f = Source(
            report=fingerprint(cfg.model_dump(mode="json")),
            benchmarks=(),
            version="finance-1 / illustrative-1",
            configuration="standard scenarios",
            period="2027-01..2029-12",
            as_of=now(),
            assumptions="USD economic value. 36 months, 10% discount, $45,000 initial, $2,000 monthly fixed. Base 95% success and 75% realization.",
            limitation="Hypothetical assumptions independent of benchmark outcomes. No realized savings or spending authority.",
        )
        sources[f.report] = f
        forecasts: list[Cell] = []
        for variant in ("conservative", "base", "aggressive"):
            forecast = simulated[variant]
            add(
                forecasts,
                f,
                variant,
                "forecast",
                "hypothetical forecast",
                None,
                roi=(forecast["loaded_roi"], "ratio"),
                npv=(forecast["npv"], "USD"),
                annual_irr=(forecast["irr_annual"], "ratio"),
                payback=(forecast["payback_month"], "months"),
                tco=(forecast["tco"], "USD"),
            )
        add(
            forecasts,
            f,
            "sensitivity",
            "forecast",
            "hypothetical forecast",
            None,
            largest_npv_driver=(simulated["sensitivity"][0]["parameter"], "factor"),
            npv_change=(simulated["sensitivity"][0]["delta_npv"], "USD"),
        )
        cells["forecast"] = tuple(forecasts)
        catalog = Catalog(approved=now(), sources=sources, rows=cells).model_dump(
            mode="json"
        )
        digest = fingerprint(catalog)
        t.state["executive"] = {
            "catalog": catalog,
            "digest": digest,
            "policy": t.policy.version,
            "pricing": pricing,
        }
        t.log("publish", "executive", "approved", digest=digest)
        return digest


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--folder", type=Path, required=True)
    p.add_argument("--store", type=Path, required=True)
    p.add_argument("--prices", type=Path, required=True)
    for name in ("baseline", "rag", "coordinated", "stress"):
        p.add_argument("--" + name, type=UUID)
    a = p.parse_args()
    selected: dict[Cohort, UUID] = {}
    for key in ("baseline", "rag", "coordinated", "stress"):
        if getattr(a, key):
            selected[key] = getattr(a, key)
    print(
        publish(
            Control(a.folder),
            "qa",
            a.store,
            selected,
            Book.model_validate_json(a.prices.read_bytes()),
        )
    )


if __name__ == "__main__":
    main()
