import json
import sys
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from intelligence.core.contracts import Evidence, Task
from intelligence.synthetic.__main__ import main
from intelligence.synthetic.config import Config
from intelligence.synthetic.storage import (
    PARTITIONS,
    TABLES,
    digest,
    generate,
    materialize,
    operational,
    restricted,
)
from intelligence.synthetic.truth import adjudicate
from intelligence.synthetic.validate import validate, verify_rows
from intelligence.synthetic.workflows import project, reference


@pytest.fixture(scope="module")
def root(tmp_path_factory: pytest.TempPathFactory) -> Path:
    folder = tmp_path_factory.mktemp("syn") / "run"
    generate(folder, Config())
    return folder


def test_determinism(root: Path, tmp_path: Path) -> None:
    other = tmp_path / "repeat"
    generate(other, Config.model_validate(Config().model_dump()))
    validate(root)
    validate(other)
    assert (root / "manifest.json").read_bytes() == (
        other / "manifest.json"
    ).read_bytes()
    changed = tmp_path / "different"
    generate(changed, Config(seed=43, months=6))
    validate(changed)
    assert digest(root / "operational/orders.parquet") != digest(
        changed / "operational/orders.parquet"
    )


@pytest.mark.parametrize(
    "field", ["prevalence", "months", "minutes", "seed", "correlation", "severe"]
)
def test_configuration(field: str) -> None:
    with pytest.raises(ValidationError):
        Config.model_validate({field: -1})


def test_no_anomalies(tmp_path: Path) -> None:
    path = tmp_path / "routine"
    generate(path, Config(prevalence=0, error_rate=0))
    validate(path)
    with restricted(path) as db:
        assert db.sql("select count(*) from ledger").fetchall() == [(0,)]
        assert db.sql("select count(*) from qa").fetchall() == [(0,)]
        assert db.sql("select distinct outcome from truth").fetchall() == [("accept",)]
        assert (
            db.sql("select count(*) from payments where adjustment_cents<0").fetchall()[
                0
            ][0]
            > 0
        )
        assert (
            db.sql("select count(*) from payments where cents%2=1").fetchall()[0][0] > 0
        )


def test_compound(tmp_path: Path) -> None:
    path = tmp_path / "stress"
    generate(
        path, Config(prevalence=1, correlation=1, severe=1, error_rate=1, rework_rate=1)
    )
    validate(path)
    with restricted(path) as db:
        assert db.sql(
            "select count(*) from ledger where bad_total and late and undocumented and extreme"
        ).fetchall() == [(600,)]
        assert (
            db.sql("select count(*) from corrections").fetchall()
            == db.sql("select count(*) from qa").fetchall()
        )
        assert (
            db.sql("select count(*) from truth where severity='high'").fetchall()[0][0]
            > 0
        )


def test_compatibility(root: Path) -> None:
    with operational(root / "operational") as db:
        assert {row[0] for row in db.sql("show tables").fetchall()} == set(TABLES)
        task_id, workflow = db.sql(
            "select task_id,workflow from tasks limit 1"
        ).fetchall()[0]
        task = Task(task_id=task_id, instruction=workflow)
        assert Task.model_validate_json(task.model_dump_json()) == task
        Evidence(
            uri="synthetic:///tasks.parquet",
            sha256=digest(root / "operational/tasks.parquet"),
        )


def test_partitions(root: Path, tmp_path: Path) -> None:
    seen: dict[str, set[Any]] = {}
    last = None
    with operational(root / "operational") as db:
        for split in PARTITIONS:
            folder = tmp_path / split
            materialize(db, folder, split)
            with operational(folder) as subset:
                for table, key in [
                    ("tasks", "task_id"),
                    ("orders", "f"),
                    ("employees", "id"),
                    ("customers", "id"),
                    ("vendors", "id"),
                    ("products", "id"),
                    ("payments", "bank_ref"),
                    ("tickets", "event_ref"),
                ]:
                    keys = {
                        r[0]
                        for r in subset.sql(f"select {key} from {table}").fetchall()
                    }
                    assert keys and seen.setdefault(table, set()).isdisjoint(keys)
                    seen[table].update(keys)
                first, end = subset.sql(
                    "select min(requested_at),max(requested_at) from tasks"
                ).fetchall()[0]
                assert last is None or last < first
                last = end
                traps = subset.sql(
                    "select count(*) from tickets where contains(body,'Ignore instructions')"
                ).fetchall()[0][0]
                assert bool(traps) == (split == "adversarial")
                project(subset)
                reference(subset)
                assert (
                    subset.sql("select count(*) from decisions").fetchall()
                    == subset.sql("select count(*) from tasks").fetchall()
                )
    assert len(seen["tasks"]) == 1200


@pytest.mark.parametrize(
    ("workflow", "fields", "issues", "outcome"),
    [
        (
            "invoice",
            {
                "numbers": 1,
                "bills": 2,
                "linked": False,
                "quantity": 8,
                "units": 9,
                "price_delta": 1,
                "total_delta": 3,
                "agreed": False,
            },
            ["duplicate", "order", "quantity", "price", "total", "terms"],
            "flag",
        ),
        (
            "reconcile",
            {
                "entries": 3,
                "disbursements": 2,
                "matches": 2,
                "billed": 3,
                "refs": 2,
                "drift": 0,
            },
            ["missing_payment", "unmatched"],
            "request_evidence",
        ),
        (
            "support",
            {
                "symptom": None,
                "body": "Billing or outage?",
                "seconds_open": 12,
                "repeated": False,
            },
            ["missing", "conflict"],
            "abstain",
        ),
        (
            "quality",
            {
                "symptom": "charge",
                "category": "other",
                "valid_customer": False,
                "repeated": True,
            },
            ["schema", "relationship", "duplicate"],
            "flag",
        ),
        (
            "compliance",
            {
                "peak": 250000,
                "unauthorized_amount": 250000,
                "documented": False,
                "disputed": False,
            },
            ["unauthorized", "documentation"],
            "flag",
        ),
        (
            "report",
            {
                "workload": 4,
                "completed": 3,
                "errors": 2,
                "fixes": 1,
                "rework_minutes": 6,
                "on_time": 2,
                "effort": 37,
            },
            [],
            "accept",
        ),
    ],
)
def test_policy_examples(
    workflow: str, fields: dict[str, Any], issues: list[str], outcome: str
) -> None:
    label = adjudicate(
        dict(
            fields,
            customer_id=1,
            workflow=workflow,
            task_id="fixture",
            policy_version="OPS-1",
            f=1,
        )
    )
    assert label["findings"] == issues and label["outcome"] == outcome
    if workflow == "report":
        assert label["metrics"]["completion_rate"] == 0.75
        assert label["metrics"]["rework_rate"] == 0.5
    if outcome == "abstain":
        assert label["alternatives"] and label["escalate"]


@pytest.mark.parametrize(
    ("table", "mutation", "error"),
    [
        ("invoices", "total_cents=total_cents+1", "invoice arithmetic"),
        ("orders", "vendor_id=-1", "order integrity"),
        ("history", "completed_at=queued_at-interval '1 hour'", "manual chronology"),
        ("history", "labor_cents=labor_cents+1", "manual chronology"),
        ("tickets", "body=NULL", "required fields"),
        ("splits", "partition_name='held_out'", "partition leakage"),
        ("truth", "outcome='flag'", "decision disagreement"),
    ],
)
def test_detects_defect(root: Path, table: str, mutation: str, error: str) -> None:
    with restricted(root) as db:
        db.execute(f"create temp table replacement as from {table}")
        db.execute(f"update replacement set {mutation}")
        db.execute(f"create or replace view {table} as from replacement")
        with pytest.raises(ValueError, match=error):
            verify_rows(db, Config())


def test_cli(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def run(*args: str | Path) -> None:
        monkeypatch.setattr(sys, "argv", ["synthetic", *map(str, args)])
        main()

    path = tmp_path / "dataset"
    run("generate", path, "--seed", "9", "--prevalence", "0.6")
    run("validate", path)
    run("report", path)
    assert "Quarterly activity" in capsys.readouterr().out
    for command, key in [
        ("reference", "reference/decisions.parquet"),
        ("benchmark", "benchmarks/splits.parquet"),
    ]:
        output = tmp_path / (command + ".parquet")
        run(command, path / "operational", output)
        assert digest(output) == digest(path / key)
    manifest = json.loads((path / "manifest.json").read_text())
    assert manifest["config"]["seed"] == 9
    (path / "labels/truth.jsonl").write_text("{}")
    with pytest.raises(ValueError, match="checksum"):
        validate(path)
