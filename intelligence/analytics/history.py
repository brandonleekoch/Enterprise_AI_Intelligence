"""Separate reproducible analytical artifacts. No writes to the reviewer database."""

import csv
import json
import sqlite3
import sys
from collections.abc import Iterator
from contextlib import closing
from importlib.metadata import version
from pathlib import Path

from intelligence.agents.schema import fingerprint

from .models import Observation, Policy, Report


def record(
    folder: Path,
    method: str,
    cfg: Policy,
    selection: Report,
    rows: list[Observation],
    result: Report,
) -> Report:
    manifest = {
        "engine": "analytics-1",
        "method": method,
        "policy": cfg.model_dump(),
        "selection": selection,
        "python": sys.version.split()[0],
        "libraries": {
            lib: version(lib) for lib in ("numpy", "scipy", "duckdb", "pydantic")
        },
        "input_sha256": fingerprint([r.model_dump(mode="json") for r in rows]),
        "source_evaluations": [r.id for r in rows],
        "configurations": sorted({json.dumps(r.configuration_key) for r in rows}),
        "output_sha256": fingerprint(result),
    }
    key = fingerprint(manifest)
    payload = {"analysis": key, "manifest": manifest, "result": result}
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    with closing(sqlite3.connect(folder / "analytics.sqlite")) as db, db:
        db.execute(
            "create table if not exists reports(id text primary key,created text default current_timestamp,body text)"
        )
        body = json.dumps(payload, sort_keys=True, allow_nan=False)
        db.execute("insert or ignore into reports(id,body) values(?,?)", (key, body))
        if db.execute("select body from reports where id=?", (key,)).fetchone() != (
            body,
        ):
            raise ValueError("stored report changed")
    return payload


def flatten(obj: object, path: str = "result") -> Iterator[tuple[str, str]]:
    if isinstance(obj, dict) and obj:
        for k, v in obj.items():
            yield from flatten(v, f"{path}.{k}")
    elif isinstance(obj, list) and obj and isinstance(obj[0], dict):
        for i, v in enumerate(obj):
            yield from flatten(v, f"{path}[{i}]")
    else:
        yield path, json.dumps(obj, allow_nan=False)


def export(payload: Report, path: Path) -> None:
    with path.open("x", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["analysis_id", "field", "json_value"])
        for field, value in flatten(payload["result"]):
            writer.writerow([payload["analysis"], field, value])
