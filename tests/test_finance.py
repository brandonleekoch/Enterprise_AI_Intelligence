import json
import sqlite3
import sys
from contextlib import closing
from datetime import date
from decimal import Decimal as D
from pathlib import Path
from uuid import UUID

import pytest

from intelligence.analytics.source import load
from intelligence.evaluation.benchmark import benchmark
from intelligence.evaluation.score import Rubric
from intelligence.finance.__main__ import main, save
from intelligence.finance.forecast import economics, forecast, irr, npv, scenarios
from intelligence.finance.ledger import (
    allocate,
    analyze,
    charge,
    compare_reports,
    entry,
    total,
)
from intelligence.finance.model import Book, Scenario
from intelligence.providers.operational import Settings
from intelligence.synthetic.config import Config
from intelligence.synthetic.storage import generate

BOOK = Book.model_validate_json(Path("docs/synthetic-prices.json").read_bytes())


@pytest.mark.parametrize("weights", [[1, 1, 1], [0, 0, 0], [1, 0, 20], [5]])
def test_allocation(weights: list[int]) -> None:
    values = allocate(D("100.01"), weights)
    assert sum(values) == D("100.01") and min(values) >= 0
    assert charge(D(".01"), 3) == D(".03")
    assert charge(None, 2) is None and charge(D(1), None) is None
    assert total([None, D(3)]) is None


def test_price_and_evidence() -> None:
    p = BOOK.tariffs[0]
    assert BOOK.price("mock", p.model, p.start) == p
    assert BOOK.price("mock", p.model, date(2019, 12, 31)).request is None
    with pytest.raises(ValueError, match="ambiguous"):
        BOOK.model_copy(update={"tariffs": (p, p)}).price(p.provider, p.model, p.start)
    for key in ("documented_cash", "exposure_per_error"):
        with pytest.raises(ValueError):
            Book.model_validate(BOOK.model_dump() | {key: 10})


def test_dcf() -> None:
    assert npv([D(-100), D(110)], D(".10")) == 0
    assert abs(irr([D(-100), D(110)])["rate"] - D(".1")) < D("1e-20")
    assert abs(irr([D(-100), D(80)])["rate"] + D(".2")) < D("1e-20")
    assert irr([D(-100), D(230), D(-132)])["status"] == "multiple_possible"
    assert irr([D(0), D(0)])["status"] == "undefined"
    assert economics(D(120), D(60), D(40))["loaded_roi"] == D(".2")
    assert economics(D(120), D(60), D(40))["benefit_cost"] == D("1.2")
    assert economics(D(0), D(0), D(0))["loaded_roi"] is None
    with pytest.raises(ValueError):
        npv([D(0)], D(-1))


def test_forecasts() -> None:
    s = Scenario()
    results = scenarios(s)
    assert results == scenarios(s)
    assert (
        results["conservative"]["npv"]
        < 0
        < results["base"]["npv"]
        < results["aggressive"]["npv"]
    )
    assert results["base"]["discounted_payback_month"] == 14
    assert results["conservative"]["payback_month"] is None
    assert results["sensitivity"][0]["parameter"] == "success"
    failed = forecast(Scenario(success=D(0), months=13))
    assert (
        failed["payback_month"] is None
        and failed["monthly"][0]["break_even_attempts"] is None
    )
    assert len(failed["annual"]) == 2
    assert abs(sum(y["tco"] for y in failed["annual"]) - failed["tco"]) < D(".00001")
    assert forecast(Scenario(volume=D(0)))["irr_monthly"]["status"] == "undefined"


def test_ledger_and_gates(tmp_path: Path) -> None:
    lab = tmp_path / "lab"
    store = tmp_path / "history"
    generate(lab, Config(prevalence=0.85, correlation=0.7, severe=0.5))
    run = benchmark(
        lab,
        store,
        "development",
        Rubric(),
        Settings(),
        rounds=5,
        coordinated=True,
        simulate_review=True,
    )
    key = UUID(run["id"])
    before = (store / "assessments.sqlite").read_bytes()
    result = analyze(store, key, BOOK)
    assert before == (store / "assessments.sqlite").read_bytes()
    summary = result["enterprise"]
    assert summary["verified"] == 29 and summary["productive"] == 24
    assert len(summary["workflow_critical"]) == 1 and summary["verified_workflows"] == 4
    assert summary["components"]["orchestration"] == D(".30")
    assert summary["requests"] == sum(
        w["requests"] for w in result["workflows"].values()
    )
    assert summary["estimated_exposure"] is None and result["documented_cash"] is None
    for parts in result["attribution"].values():
        assert sum(v["tco"] for v in parts.values()) == summary["tco"]
    defect = next(r for r in result["ledger"] if r["critical"])
    assert (
        defect["agent"] == "compliance"
        and defect["completed"]
        and not defect["productive"]
    )
    assert defect["minutes"]["correction"] == 8
    assert defect["recovered_minutes"] < 0
    assert defect["recorded_micro_usd"] == 0 and defect["components"]["inference"] > 0
    assert compare_reports(result, result)["difference"]["net_hours"] == 0
    with pytest.raises(ValueError, match="unmatched"):
        compare_reports(result, result | {"ledger": []})
    facts: dict[str, object] = {}
    _, obs = load(store, key, financial=facts)
    r = obs[0]
    f = facts[r.id]
    assert isinstance(f, dict)
    assert (
        entry(r, f, BOOK.model_copy(update={"tariffs": ()}), None)["components"][
            "inference"
        ]
        is None
    )
    for changes in [{"tokens": None}, {"retries": 1, "attempts": 2}]:
        row = entry(r, f | {"card": f["card"].model_copy(update=changes)}, BOOK, None)
        assert row["components"]["inference"] is None


def test_cli(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    args = ["finance", "forecast", "--output", str(tmp_path)]
    monkeypatch.setattr(sys, "argv", args + ["--csv", str(tmp_path / "out.csv")])
    main()
    one = json.loads(capsys.readouterr().out)
    assert "result.npv" in (tmp_path / "out.csv").read_text()
    monkeypatch.setattr(sys, "argv", args)
    main()
    assert json.loads(capsys.readouterr().out) == one
    save(tmp_path, "forecast", {"version": 2}, one["result"])
    with closing(sqlite3.connect(tmp_path / "finance.sqlite")) as db, db:
        assert db.execute("select count(*) from reports").fetchone() == (2,)
        db.execute("update reports set body='{}'")
    with pytest.raises(ValueError, match="changed"):
        main()
