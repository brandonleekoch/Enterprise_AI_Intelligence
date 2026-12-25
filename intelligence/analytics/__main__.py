"""Offline statistical analysis. Only explicit development benchmarks are read."""

import argparse
import json
from pathlib import Path
from uuid import UUID

from .history import export, record
from .models import Observation, Policy, Report
from .monitor import monitor
from .profile import critical, profiles, propagation, risk
from .scenario import scenario
from .source import load
from .statistics import compare, verify


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "method",
        choices=(
            "profile",
            "compare",
            "trends",
            "regressions",
            "anomalies",
            "risk",
            "scenario",
        ),
    )
    p.add_argument("benchmarks", nargs="*", type=UUID)
    p.add_argument("--store", type=Path, default=Path("artifacts/reviewer"))
    p.add_argument("--output", type=Path, default=Path("artifacts/analysis"))
    p.add_argument("--csv", type=Path)
    p.add_argument("--policy", type=Path)
    p.add_argument("--role")
    p.add_argument("--level", choices=["agent", "workflow"], default="agent")
    p.add_argument(
        "--by",
        choices=[
            "role",
            "department",
            "model",
            "provider",
            "complexity",
            "risk",
            "workflow",
            "version",
            "instruction",
            "configuration",
            "partition",
            "batch",
            "period",
        ],
        default="role",
    )
    p.add_argument("--independent", action="store_true")
    p.add_argument("--control", action="store_true")
    a = p.parse_args()
    cfg = Policy.model_validate_json(a.policy.read_bytes()) if a.policy else Policy()
    selection: Report = {
        "by": a.by,
        "role": a.role,
        "level": a.level,
        "independent": a.independent,
        "control": a.control,
    }
    result: Report
    if a.method == "scenario":
        if a.benchmarks:
            p.error("scenario takes no historical data")
        rows = scenario(cfg.seed, inject=not a.control)
        selection["origin"] = (
            "ILLUSTRATIVE SYNTHETIC CONTROL"
            if a.control
            else "ILLUSTRATIVE INJECTED SCENARIO"
        )
        result = monitor(rows, cfg)
    else:
        if not a.benchmarks or (a.method == "compare" and len(a.benchmarks) != 2):
            p.error("specify benchmark IDs, exactly two for comparison")
        if a.control or (a.independent and a.method != "compare"):
            p.error("inapplicable options")
        selected: set[str] = set()
        groups: list[list[Observation]] = []
        all_rows = []
        sources = []
        for key in a.benchmarks:
            info, raw = load(a.store, key)
            selected.update(
                k
                for k, v in info["selected_roles"].items()
                if not a.role or v == a.role
            )
            all_rows.extend(raw)
            group = [
                r
                for r in raw
                if r.level == a.level and (not a.role or r.role == a.role)
            ]
            verify(group)
            groups.append(group)
            sources.append(
                {
                    k: info[k]
                    for k in (
                        "id",
                        "manifest",
                        "dataset",
                        "partition",
                        "eligible",
                        "rubric",
                        "configuration",
                        "index",
                        "started",
                    )
                }
            )
        selection.update(origin="measured synthetic benchmark", sources=sources)
        rows = [r for group in groups for r in group]
        if a.method == "compare":
            result = compare(groups[0], groups[1], cfg, paired=not a.independent)
            result["critical"] = critical(rows)
            result["eligible_population"] = (
                [len(g) for g in groups]
                if a.level == "workflow"
                else [s["eligible"] for s in sources]
            )
        else:
            verify(rows)
            if len({r.id for r in rows}) != len(rows):
                raise ValueError("duplicate evaluation selection")
            if a.method == "profile":
                result = profiles(
                    rows, cfg, a.by, len(selected) if a.level == "agent" else None
                )
                result["critical"] = critical(rows)
            elif a.method == "risk":
                result = risk(rows, cfg, propagation(all_rows))
                result["propagation"] = [
                    e
                    for e in propagation(all_rows)
                    if any(r.id in (e["child"], e["parent"]) for r in rows)
                ]
            else:
                result = monitor(rows, cfg)
                if a.method == "regressions":
                    result.pop("anomalies")
                if a.method == "anomalies":
                    result["alerts"] = critical(rows)
        if a.method == "risk":
            rows = all_rows
    payload = record(a.output, a.method, cfg, selection, rows, result)
    if a.csv:
        export(payload, a.csv)
    print(json.dumps(payload, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
