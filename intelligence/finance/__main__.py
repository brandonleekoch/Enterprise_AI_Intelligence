"""Run offline financial reports and retain immutable-by-convention snapshots."""

import argparse
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from uuid import UUID

from pydantic_core import to_jsonable_python

from intelligence.agents.schema import fingerprint
from intelligence.analytics.history import export
from intelligence.analytics.models import Policy, Report

from .forecast import forecast, scenarios
from .ledger import analyze, compare_reports
from .model import Book, Scenario


def save(folder: Path, method: str, config: Report, result: Report) -> Report:
    body = to_jsonable_python(result)
    manifest = {
        "engine": "finance-1",
        "method": method,
        "currency": "USD",
        "python": sys.version.split()[0],
        "assumptions": to_jsonable_python(config),
        "resampling": Policy().model_dump(),
        "result_sha256": fingerprint(body),
    }
    key = fingerprint(manifest)
    report = {"analysis": key, "manifest": manifest, "result": body}
    folder.mkdir(exist_ok=True, parents=True, mode=0o700)
    with closing(sqlite3.connect(folder / "finance.sqlite")) as db, db:
        db.execute(
            "create table if not exists reports(id text primary key,created text default current_timestamp, body text)"
        )
        encoded = json.dumps(report, sort_keys=True, allow_nan=False)
        db.execute(
            "insert or ignore into reports(id,body) values (?,?)", (key, encoded)
        )
        if db.execute("select body from reports where id=?", (key,)).fetchone() != (
            encoded,
        ):
            raise ValueError("changed historical report")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "method", choices=["summary", "compare", "forecast", "scenarios"]
    )
    parser.add_argument("benchmarks", nargs="*", type=UUID)
    parser.add_argument("--store", type=Path, default=Path("artifacts/reviewer"))
    parser.add_argument("--output", type=Path, default=Path("artifacts/finance"))
    parser.add_argument("--prices", type=Path)
    parser.add_argument("--scenario", type=Path)
    parser.add_argument("--csv", type=Path)
    a = parser.parse_args()
    config: Report = {}
    if a.method in ("summary", "compare"):
        if (
            not a.prices
            or a.scenario
            or len(a.benchmarks) != (1 if a.method == "summary" else 2)
        ):
            parser.error("supply --prices and one summary ID or two comparison IDs")
        book = Book.model_validate_json(a.prices.read_bytes())
        items = [analyze(a.store, key, book) for key in a.benchmarks]
        config = {
            "book": book.model_dump(),
            "sources": [
                {
                    "benchmark": x["benchmark"]["id"],
                    "dataset": x["benchmark"]["manifest"],
                    "cards": x["benchmark"]["cards"] + x["benchmark"]["workflows"],
                    "input_sha256": fingerprint(
                        to_jsonable_python(
                            [x["benchmark"], x["ledger"], x["workflows"]]
                        )
                    ),
                }
                for x in items
            ],
        }
        result = items[0] if len(items) == 1 else compare_reports(*items)
    else:
        if a.benchmarks or a.prices:
            parser.error("scenario forecasts require assumptions only")
        s = (
            Scenario.model_validate_json(a.scenario.read_bytes())
            if a.scenario
            else Scenario()
        )
        config = s.model_dump()
        result = scenarios(s) if a.method == "scenarios" else forecast(s)
    report = save(a.output, a.method, config, result)
    if a.csv:
        export(report, a.csv)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
