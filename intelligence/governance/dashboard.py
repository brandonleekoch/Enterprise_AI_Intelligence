"""Offline reviewer export. No import of this module from the public API."""

import json
from pathlib import Path
from statistics import mean
from uuid import uuid4

from intelligence.analytics.models import Policy, Report
from intelligence.analytics.monitor import monitor
from intelligence.analytics.profile import profile
from intelligence.analytics.scenario import scenario
from intelligence.analytics.source import load
from intelligence.analytics.statistics import compare
from intelligence.finance.ledger import analyze
from intelligence.finance.model import Book
from intelligence.observability.monitor import health
from intelligence.retrieval.models import DEPT

from .control import Control
from .desk import Desk
from .policy import now


def public_catalog(raw: Report) -> Report:
    """Use unique public configuration names instead of internal review identifiers."""
    aliases = {key: value["configuration"] for key, value in raw["sources"].items()}
    if len(set(aliases.values())) != len(aliases):
        raise ValueError("ambiguous source")
    raw["sources"] = {
        aliases[key]: {k: v for k, v in source.items() if k != "report"}
        for key, source in raw["sources"].items()
    }
    for batch in raw["rows"].values():
        for cell in batch:
            cell["source"] = aliases[cell["source"]]
    return raw


def prepare(folder: Path, store: Path) -> Report:
    g = Control(folder)
    _, catalog = Desk(g, "board").read(uuid4(), "mock", "ops-sim-v1")
    with g._tx("qa", "publish") as t:
        telemetry = health(list(t.state["traces"].values()), t.policy.objectives, now())
    result: Report = {}
    arms = {}
    book = Book.model_validate_json(Path("docs/synthetic-prices.json").read_bytes())
    for name in ("stress", "baseline", "rag", "coordinated"):
        key = catalog.sources[catalog.rows[name][0].source].benchmarks[0]
        details: Report = {}
        _, rows = load(store, key, financial=details)
        arms[name] = [r for r in rows if r.level == "agent"]
        costs = analyze(store, key, book)
        groups = {}
        for role in ("portfolio", *DEPT):
            batch = [
                r for r in rows if r.level == "agent" and role in ("portfolio", r.role)
            ]
            if len(batch) < 3:
                raise ValueError("small group")
            p = profile(batch, Policy())
            money = (
                costs["enterprise"]
                if role == "portfolio"
                else costs["attribution"]["agent"][role]
            )
            cards = [details[r.id]["card"] for r in batch]
            groups[role] = {
                "department": batch[0].department if role != "portfolio" else "All",
                "version": batch[0].version,
                "passed": sum(r.status == "pass" for r in batch),
                "pass_rate": sum(r.status == "pass" for r in batch) / len(batch),
                "dimensions": {
                    k: mean(v for c in cards if (v := c.dimensions[k]) is not None)
                    if any(c.dimensions[k] is not None for c in cards)
                    else None
                    for k in cards[0].dimensions
                },
                "stats": {
                    k: p[k]
                    for k in (
                        "rates",
                        "distribution",
                        "clusters",
                        "precision",
                        "recall",
                        "f1",
                    )
                },
                "costs": {
                    k: money[k]
                    for k in (
                        "cost_per_attempt",
                        "cost_per_completion",
                        "allocated_fixed",
                        "allocated_initial",
                        "quality_adjusted_rate",
                        "input_tokens",
                        "output_tokens",
                        "retries",
                        "requests",
                    )
                }
                | {"operating_roi": money["economics"]["operating_roi"]},
            }
        graphs = []
        for file in sorted((store / str(key)).glob("output-*/snapshot.json")):
            state = json.loads(file.read_bytes())["state"]
            wid = state["identity"]["workflow_id"]
            parent = next(
                r for r in rows if r.level == "workflow" and r.workflow == wid
            )
            assignments = state["plan"]["assignments"]
            roles = {a["task"]: a["agent"] for a in assignments}
            graphs.append(
                {
                    "label": file.parent.name,
                    "status": state["status"],
                    "score": parent.values["score"],
                    "evaluation": parent.status,
                    "critical": bool(parent.gates),
                    "reviews": len(state["decisions"]),
                    "cost": costs["attribution"]["workflow"][wid]["variable"],
                    "nodes": [
                        {
                            "role": a["agent"],
                            "status": a["status"],
                            "requires": [
                                roles[k]
                                for x in assignments
                                if x["task"] == a["task"]
                                for k in x["requires"]
                            ],
                            "handoffs": [
                                h["receiver"]
                                for h in state["handoffs"]
                                if h["origin"] == a["agent"]
                            ],
                        }
                        for a in state["progress"]
                    ],
                }
            )
        result[name] = {"groups": groups, "graphs": graphs}
    comparison = compare(arms["baseline"], arms["rag"], Policy())
    demo = monitor(scenario(), Policy())
    return {
        "catalog": public_catalog(catalog.model_dump(mode="json")),
        "samples": result,
        "comparison": {
            r["metric"]: {
                k: r[k]
                for k in (
                    "ci",
                    "adjusted_p",
                    "practical",
                    "status",
                    "independent_units",
                )
            }
            for r in comparison["metrics"]
            if r["metric"] in ("accuracy", "latency", "score")
        },
        "telemetry": telemetry,
        "illustration": {
            "series": [
                {
                    "day": x["period"],
                    "accuracy": x["values"]["accuracy"],
                    "latency": x["values"]["latency"],
                    "mix": x["values"]["mix"],
                }
                for x in demo["series"]
            ],
            "alerts": len(demo["alerts"]),
            "anomalies": [
                {"day": x["period"], "metric": x["metric"]} for x in demo["anomalies"]
            ],
        },
    }


if __name__ == "__main__":
    import sys

    print(
        json.dumps(
            prepare(Path(sys.argv[1]), Path(sys.argv[2])),
            default=str,
            sort_keys=True,
            separators=(",", ":"),
        )
    )
