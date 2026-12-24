import hashlib
import json
from pathlib import Path
from typing import Any

import duckdb
from duckdb import DuckDBPyConnection

from .config import Config
from .generate import build
from .truth import write_labels
from .workflows import project, reference

VERSION = "syn-1"
TABLES = [
    "departments",
    "customers",
    "employees",
    "vendors",
    "products",
    "policies",
    "orders",
    "invoices",
    "payments",
    "transactions",
    "tickets",
    "tasks",
    "history",
    "qa",
    "corrections",
]
PRIVATE = {"ledger": "injections", "decisions": "reference", "splits": "benchmarks"}
FLAGS = [
    "dup_invoice",
    "bad_total",
    "broken_po",
    "missing_payment",
    "dup_payment",
    "unmatched",
    "bad_category",
    "late",
    "missing_field",
    "broken_customer",
    "unauthorized",
    "undocumented",
    "conflict",
    "ambiguous",
    "bad_terms",
    "bad_amount",
    "bad_schema",
    "repeat_ticket",
    "excess",
    "markup",
    "trap",
    "extreme",
]


def database() -> DuckDBPyConnection:
    return duckdb.connect(
        config={
            "threads": 1,
            "memory_limit": "1GB",
            "autoload_known_extensions": False,
            "autoinstall_known_extensions": False,
        }
    )


def quote(path: Path) -> str:
    return "'" + str(path.resolve()).replace("'", "''") + "'"


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def operational(folder: Path) -> DuckDBPyConnection:
    """Read only named operational files. Pass a directory mounted without siblings."""
    db = database()
    for name in TABLES:
        db.execute(
            f"create view {name} as select * from read_parquet({quote(folder / (name + '.parquet'))})"
        )
    return db


def export(db: DuckDBPyConnection, name: str, path: Path) -> dict[str, Any]:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    db.execute(
        f"copy (select * from {name} order by all) to {quote(path)} (format parquet,compression zstd,row_group_size 32768)"
    )
    return {
        "sha256": digest(path),
        "rows": db.execute(f"select count(*) from {name}").fetchall()[0][0],
        "schema": {col[0]: col[1] for col in db.execute(f"describe {name}").fetchall()},
    }


def partition(db: DuckDBPyConnection) -> None:
    db.execute("""create or replace temp table splits as select task_id,f,
    ['development','validation','held_out','adversarial'][1+cohort] as partition_name
    from tasks join orders using(f) join vendors on vendor_id=id""")


def generate(root: Path, c: Config) -> None:
    root.mkdir(parents=True, exist_ok=False, mode=0o700)
    files = {}
    with database() as db:
        build(db, c)
        for name in TABLES:
            key = f"operational/{name}.parquet"
            files[key] = export(db, name, root / key)
        db.execute(
            f"""create table ledger as select f,part,{",".join(FLAGS)} from families where hit"""
        )
        files["injections/ledger.parquet"] = export(
            db, "ledger", root / "injections/ledger.parquet"
        )
    # Derive both consumers from persisted inputs to avoid access to hidden draws.
    with operational(root / "operational") as db:
        partition(db)
        project(db)
        reference(db)
        for name in ("decisions", "splits"):
            key = f"{PRIVATE[name]}/{name}.parquet"
            files[key] = export(db, name, root / key)
    with operational(root / "operational") as db:
        path = root / "labels/truth.jsonl"
        path.parent.mkdir(mode=0o700)
        write_labels(db, path)
        files["labels/truth.jsonl"] = {
            "sha256": digest(path),
            "rows": files["operational/tasks.parquet"]["rows"],
        }
    manifest = {
        "version": VERSION,
        "duckdb": duckdb.__version__,
        "config": c.model_dump(),
        "files": files,
        "lineage": {
            "operational": "seed + config",
            "injections": "private generator draws",
            "reference": "operational -> facts -> SQL",
            "labels": "operational -> independent joins -> Python OPS-1",
            "benchmarks": "task -> order -> vendor cohort",
        },
    }
    (root / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    )


def restricted(root: Path) -> DuckDBPyConnection:
    db = operational(root / "operational")
    for name, folder in PRIVATE.items():
        db.execute(
            f"create view {name} as select * from read_parquet({quote(root / folder / (name + '.parquet'))})"
        )
    db.execute(f"""create view truth as select * from read_json({quote(root / "labels/truth.jsonl")},format='newline_delimited',
    columns={{task_id:'UUID',workflow:'VARCHAR',findings:'VARCHAR[]',outcome:'VARCHAR',severity:'VARCHAR',escalate:'BOOLEAN',
    priority:'VARCHAR',recommended_category:'VARCHAR',approval_required:'BOOLEAN',metrics:'JSON',policy_version:'VARCHAR',
    confidence:'DOUBLE',required_evidence:'VARCHAR[]',source_ids:'VARCHAR[]',classification:'VARCHAR',uncertainty:'VARCHAR',alternatives:'VARCHAR[]'}},maximum_depth=8)""")
    return db


PARTITIONS = ("development", "validation", "held_out", "adversarial")


def materialize(db: DuckDBPyConnection, folder: Path, split: str) -> None:
    """Publish only operational rows for one split to a fresh directory."""
    cohort = PARTITIONS.index(split)
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    partition(db)
    for name in TABLES:
        if name in {"customers", "vendors", "products", "employees"}:
            clause = f"where cohort={cohort}"
        elif name in {"departments", "policies"}:
            clause = ""
        else:
            clause = f"where f in (select f from splits where partition_name='{split}')"
        db.execute(
            f"create or replace temp view scoped as select * from {name} {clause}"
        )
        export(db, "scoped", folder / (name + ".parquet"))
