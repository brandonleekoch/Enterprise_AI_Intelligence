import json
import sqlite3
import sys
from contextlib import closing
from datetime import timedelta
from pathlib import Path
from uuid import UUID

import pytest

from intelligence.analytics.__main__ import main
from intelligence.analytics.history import export
from intelligence.analytics.models import Observation, Policy
from intelligence.analytics.monitor import bucket, monitor, robust
from intelligence.analytics.profile import profile, propagation, risk
from intelligence.analytics.scenario import scenario
from intelligence.analytics.source import load
from intelligence.analytics.statistics import (
    bootstrap,
    compare,
    components,
    describe,
    holm,
    mcnemar,
    wilson,
)
from intelligence.evaluation.benchmark import benchmark
from intelligence.evaluation.score import Rubric
from intelligence.providers.operational import Settings
from intelligence.synthetic.config import Config
from intelligence.synthetic.storage import generate

CFG = Policy(draws=399)


def sample() -> list[Observation]:
    return scenario(inject=False)[:24]


def test_reference_statistics() -> None:
    d = describe([1, 2, 3, 4, 5])
    assert d["mean"] == d["median"] == 3 and d["variance"] == 2.5 and d["iqr"] == 2
    assert describe([])["mean"] is None
    assert wilson(5, 10) == pytest.approx([0.23659309, 0.76340691])
    assert wilson(0, 0) is None and mcnemar(0, 0) is None
    assert mcnemar(1, 9) == pytest.approx(22 / 1024)
    assert holm([0.01, 0.04, 0.03, None]) == [0.03, 0.06, 0.06, None]
    ci = bootstrap(list(range(21)), CFG)
    assert ci and ci[0] < 10 < ci[1] and ci == bootstrap(list(range(21)), CFG)
    assert bootstrap([1.0] * 20, CFG) is None and bootstrap([1.0, 2.0], CFG) is None
    with pytest.raises(ValueError):
        wilson(4, 3)


def test_pairs_and_sparse() -> None:
    left = sample()
    right = [
        r.model_copy(
            update={
                "id": "new" + r.id,
                "values": {
                    **r.values,
                    "score": float(i),
                    "accuracy": 0.0,
                    "latency": float(i),
                },
            }
        )
        for i, r in enumerate(left)
    ]
    comparison = compare(left, right, CFG)
    rates = comparison["metrics"][0]
    assert (
        rates["method"] == "exact McNemar"
        and rates["adjusted_p"] >= rates["raw_p"]
        and rates["significant"]
    )
    assert (
        comparison["metrics"][-1]["effect_size"] == 1
        and comparison["metrics"][-1]["raw_p"] <= 0.01
    )
    assert comparison["metrics"][-2]["method"] == "paired Wilcoxon signed rank"
    assert compare(left, left, CFG)["metrics"][0]["status"] == "not_applicable"
    assert compare(left[:4], right, CFG)["metrics"][0]["status"] == "insufficient_data"
    assert compare(left[:4], right, CFG)["metrics"][0]["excluded"] == [0, 20]
    with pytest.raises(ValueError, match="overlap"):
        compare(left, right, CFG, False)
    with pytest.raises(ValueError, match="one observation"):
        compare([*left, left[0]], right, CFG)
    independent = [
        r.model_copy(update={"cases": ("alt" + r.id,), "task": "alt" + r.id})
        for r in right
    ]
    out = compare(left, independent, CFG, False)
    assert (
        out["metrics"][0]["method"] == "Fisher exact"
        and out["metrics"][-2]["method"] == "Welch t"
    )
    assert out["metrics"][0]["independent_units"] == [24, 24]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("population", "other"),
        ("mode", "live"),
        ("partition", "held_out"),
        ("rubric", "changed"),
        ("level", "workflow"),
    ],
)
def test_reject_incompatible(field: str, value: str) -> None:
    r = sample()[0]
    other = r.model_copy(update={field: value})
    with pytest.raises(ValueError):
        compare([r], [other], CFG)
    with pytest.raises(ValueError):
        profile([r, other], CFG)


def test_connected_components() -> None:
    a = sample()
    b = [
        r.model_copy(update={"id": "b" + r.id, "workflow": str(i // 4)})
        for i, r in enumerate(a)
    ]
    assert len(set(components(a + b).values())) == 6
    out = compare(a, b, CFG)
    assert all(x["raw_p"] is None for x in out["metrics"])
    assert out["metrics"][0]["independent_units"] == [6, 6]
    x = a[0].model_copy(update={"values": {"score": None}, "status": "unverifiable"})
    p = profile([x, x], CFG)
    assert (
        p["unique_tasks"] == 1
        and p["missing_score"]["value"] == p["unverifiable"]["value"] == 1
    )
    assert p["precision"]["value"] is None and p["rates"]["accuracy"]["value"] is None
    assert p["coverage"]["value"] == 0


def test_clock_and_gaps() -> None:
    x = sample()[0]
    later = x.model_copy(update={"processed": x.processed + timedelta(days=35)})
    assert bucket(x, CFG) == bucket(later, CFG)
    assert bucket(later, Policy(period="month", clock="processed")).month == 2
    assert bucket(later, Policy(period="week")).weekday() == 0
    t = monitor([x, later], Policy(clock="processed"))
    assert (
        t["status"] == "insufficient_data" and t["series"][1]["values"]["score"] is None
    )
    assert not t["series"][1]["ewma"] and not t["alerts"]
    assert (
        robust([1.0] * 30, 500.0, CFG) is None
        and robust([1.0, 2.0], 500.0, CFG) is None
    )


def test_injected_and_control() -> None:
    rows = scenario()
    assert rows == scenario() and all(r.scenario for r in rows)
    result = monitor(rows, CFG)
    assert result["trends"]["accuracy"]["change_index"] == 14
    assert {"latency", "accuracy", "mix", "spread"} <= {
        a["metric"] for a in result["alerts"]
    }
    assert len(result["anomalies"]) == 1 and result["anomalies"][0]["current"] == 1500
    assert all(a["streak"] >= 2 for a in result["alerts"])
    control = monitor(scenario(inject=False), CFG)
    assert not control["alerts"] and not control["anomalies"]


def test_critical_even_when_sparse() -> None:
    row = sample()[0].model_copy(
        update={
            "workflow": "flow",
            "role": "compliance",
            "gates": ("critical compliance violation",),
            "status": "fail",
        }
    )
    parent = row.model_copy(
        update={
            "id": "parent",
            "level": "workflow",
            "task": "parent",
            "gates": (row.task + " critical compliance violation",),
        }
    )
    assert len(propagation([row, parent])) == 1
    assert risk([row], CFG)["pareto"][0]["cumulative_share"] == 1
    assert monitor([row], CFG)["alerts"][0]["severity"] == "critical"


def test_history_integrity(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    lab = tmp_path / "lab"
    store = tmp_path / "history"
    generate(lab, Config())
    b = benchmark(lab, store, "development", Rubric(), Settings())
    before = (store / "assessments.sqlite").read_bytes()
    info, rows = load(store, UUID(b["id"]))
    assert info["eligible"] == 600 and len(rows) == 6
    assert all(r.requested and r.requested < r.event <= r.processed for r in rows)
    out = tmp_path / "analysis"
    monkeypatch.setattr(
        sys,
        "argv",
        ["analytics", "profile", b["id"], "--store", str(store), "--output", str(out)],
    )
    main()
    first = json.loads(capsys.readouterr().out)
    main()
    assert json.loads(capsys.readouterr().out) == first
    assert (store / "assessments.sqlite").read_bytes() == before
    export(first, tmp_path / "report.csv")
    assert "result.overall" in (tmp_path / "report.csv").read_text()
    with closing(sqlite3.connect(out / "analytics.sqlite")) as db:
        assert db.execute("select count(*) from reports").fetchone() == (1,)
    with closing(sqlite3.connect(store / "assessments.sqlite")) as db, db:
        db.execute(
            "update artifacts set body=json_set(body,'$.overall',-1) where kind='card'"
        )
    with pytest.raises(ValueError, match="modified"):
        load(store, UUID(b["id"]))
