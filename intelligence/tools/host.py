"""Trusted boundary. Only a closed, task-bound read capability crosses into an agent."""

from datetime import date, datetime
from pathlib import Path
from typing import Any, Literal
from uuid import UUID

import duckdb
from pydantic import Field

from intelligence.agents.schema import Digest, Strict, Workflow, fingerprint, sha
from intelligence.core.contracts import Evidence, Identity, ToolCall

PARTITIONS = ("development", "validation", "held_out", "adversarial")


class BenchmarkScope(Strict):
    dataset: Literal["syn-1"]
    partition: Literal["validation", "held_out", "adversarial"]
    manifest_sha256: Digest
    files: dict[str, Digest]


class Scope(Strict):
    dataset: Literal["syn-1"]
    partition: Literal["development"]
    manifest_sha256: Digest
    files: dict[str, Digest]


class Query(Strict):
    task_id: UUID
    workflow: Workflow


class Record(Strict):
    ref: str
    fields: dict[str, Any]
    evidence: Evidence


class Records(Strict):
    rows: tuple[Record, ...] = Field(max_length=32)


# Each tool has a fixed projection. A caller cannot supply a table, field or family.
ACCESS: dict[str, tuple[str, ...]] = {
    "invoice": ("policies", "orders", "invoices"),
    "reconcile": ("policies", "invoices", "payments", "transactions"),
    "support": ("policies", "tickets"),
    "quality": ("policies", "tickets", "customers"),
    "compliance": ("policies", "transactions"),
    "report": ("policies", "history", "qa", "corrections"),
}
COLUMNS = {
    "orders": "f as id,vendor_id,quantity,unit_cents,terms",
    "invoices": "id,order_id,vendor_id,invoice_no,quantity,unit_cents,total_cents,terms",
    "payments": "id,invoice_id,bank_ref,cents,adjustment_cents",
    "transactions": "id,payment_id,invoice_id,amount_cents,approver,receipt,register_status",
    "tickets": "id,customer_id,opened_at,responded_at,symptom,category,body,event_ref,prior_reference",
    "history": "history_id as id,queued_at,completed_at,handling_minutes",
    "qa": "history_id as id",
    "corrections": "history_id as id,fix_minutes",
}
LIMITED = {
    ("reconcile", "invoices"): "id,total_cents",
    ("reconcile", "transactions"): "id,payment_id,invoice_id,amount_cents",
    ("compliance", "transactions"): "id,amount_cents,approver,receipt,register_status",
    (
        "support",
        "tickets",
    ): "id,opened_at,responded_at,symptom,category,body,event_ref,prior_reference",
    ("quality", "tickets"): "id,customer_id,symptom,category,event_ref,prior_reference",
}
FILES = set(COLUMNS) | {"tasks", "customers", "policies", "vendors"}


def validate_row(tool: str, workflow: Workflow, fields: dict[str, Any]) -> None:
    """Allow dirty ticket fields only where detecting them is the tool's purpose."""
    for key, value in fields.items():
        if (
            tool == "tickets"
            and workflow == "quality"
            and key in {"category", "symptom", "customer_id"}
            and (value is None or type(value) in (str, int, bool, float))
        ):
            continue
        if value is None and key in {"symptom", "prior_reference", "completed_at"}:
            continue
        expected: type = int
        if key.endswith("_at"):
            expected = datetime
        elif key == "receipt":
            expected = bool
        elif (
            tool == "policies"
            and key == "id"
            or key
            in {
                "category",
                "body",
                "symptom",
                "prior_reference",
                "event_ref",
                "invoice_no",
                "approver",
                "register_status",
            }
        ):
            expected = str
        if type(value) is not expected:
            raise ValueError("invalid tool result type")


class Host:
    def __init__(self, folder: Path, *, partition: str = "development"):
        cohort = PARTITIONS.index(partition)
        paths = {p.name: p for p in folder.iterdir()}
        if (
            folder.is_symlink()
            or set(paths) != {"scope.json", *(name + ".parquet" for name in FILES)}
            or any(p.is_symlink() or not p.is_file() for p in paths.values())
        ):
            raise PermissionError("expected a dedicated development export")
        raw = paths["scope.json"].read_bytes()
        self.scope: Scope | BenchmarkScope = (
            BenchmarkScope.model_validate_json(raw)
            if cohort
            else Scope.model_validate_json(raw)
        )
        if self.scope.partition != partition:
            raise PermissionError("wrong partition")
        self.digest = sha(raw)
        if set(self.scope.files) != FILES:
            raise PermissionError("invalid inventory")
        self._db = duckdb.connect(
            config={
                "threads": 1,
                "autoload_known_extensions": False,
                "autoinstall_known_extensions": False,
            }
        )
        for name, expected in self.scope.files.items():
            path = paths[name + ".parquet"]
            if (
                any(ch in str(path) for ch in "*?[]")
                or sha(path.read_bytes()) != expected
            ):
                raise PermissionError("scope integrity")
            self._db.execute(
                f"create table {name} as select * from read_parquet(?)",
                [str(path.resolve())],
            )
        self._db.execute("set enable_external_access=false")
        if self._db.execute(
            """select 1 from vendors where cohort is distinct from ?
            union all select 1 from customers where cohort is distinct from ?
            union all select 1 from orders anti join vendors on vendor_id=id
            union all select 1 from tasks anti join orders using(f) limit 1""",
            [cohort, cohort],
        ).fetchone():
            raise PermissionError("cross-partition data")
        for table in COLUMNS.keys() - {"orders"}:
            if self._db.execute(
                f"select 1 from {table} anti join orders using(f) limit 1"
            ).fetchone():
                raise PermissionError("orphaned resource")

    def close(self) -> None:
        self._db.close()

    def task_date(self, task: Query) -> date:
        row = self._db.execute(
            "select requested_at from tasks where task_id=? and workflow=? and policy_version='OPS-1'",
            [task.task_id, task.workflow],
        ).fetchone()
        if not row or not isinstance(row[0], datetime):
            raise ValueError("invalid authorization")
        return row[0].date()

    def task_count(self) -> int:
        row = self._db.execute(
            "select count(*) from tasks where policy_version='OPS-1'"
        ).fetchone()
        return int(row[0]) if row else 0

    def tasks(self, workflow: Workflow, limit: int) -> list[Query]:
        if not 1 <= limit <= 500:
            raise ValueError("batch limit")
        return [
            Query(workflow=workflow, task_id=r[0])
            for r in self._db.execute(
                "select task_id from tasks where workflow=? order by task_id limit ?",
                [workflow, limit],
            ).fetchall()
        ]

    def describe_task(self, task_id: UUID) -> tuple[int, Workflow]:
        rows = self._db.execute(
            "select f,workflow from tasks where task_id=? and policy_version='OPS-1'",
            [task_id],
        ).fetchall()
        if len(rows) != 1:
            raise PermissionError("task outside authorized scope")
        return int(rows[0][0]), Query(task_id=task_id, workflow=rows[0][1]).workflow

    def paired_selection(
        self, allowed: tuple[Workflow, ...], rank: int = 1
    ) -> tuple[UUID, ...]:
        """One real task per capability, keeping available case siblings together."""
        rows = self._db.execute(
            """with eligible as (
        select task_id,workflow,f,count(*) over(partition by f) available
        from tasks where workflow in (select unnest(?)) and policy_version='OPS-1')
        select task_id from eligible qualify row_number() over(partition by workflow order by available desc,f,task_id)=?
        order by f,workflow""",
            [list(allowed), rank],
        ).fetchall()
        return tuple(r[0] for r in rows)

    def bind(self, task: Query) -> "Registry":
        rows = self._db.execute(
            "select f from tasks where task_id=? and workflow=? and policy_version='OPS-1'",
            [task.task_id, task.workflow],
        ).fetchall()
        if len(rows) != 1:
            raise PermissionError("task outside scope")
        return Registry(self._db, task, rows[0][0])


class Registry:
    def __init__(self, db: duckdb.DuckDBPyConnection, task: Query, family: int):
        self._db = db
        self._task = task
        self._family = family
        self.calls: list[ToolCall] = []
        self.evidence: list[Evidence] = []

    def read(self, name: str, arguments: dict[str, Any]) -> Records:
        status: Literal["denied", "failed", "succeeded"] = "denied"
        known = name in ACCESS[self._task.workflow]
        try:
            if not known or Query.model_validate(arguments) != self._task:
                raise PermissionError("tool outside task")
            status = "failed"
            if name == "policies":
                sql = "select version as id, approval_cents, urgent_hours, standard_hours from policies where version=?"
                params: list[Any] = ["OPS-1"]
            elif name == "customers":
                sql = "select id from customers where id in (select customer_id from tickets where f=?)"
                params = [self._family]
            else:
                columns = LIMITED.get((self._task.workflow, name), COLUMNS[name])
                sql = f"select {columns} from {name} where f=? order by id limit 33"
                params = [self._family]
            cursor = self._db.execute(sql, params)
            keys = [c[0] for c in cursor.description]
            records = []
            for row in cursor.fetchall():
                ref = f"{name}/{row[0]}"
                fields = dict(zip(keys, row, strict=True))
                validate_row(name, self._task.workflow, fields)
                item = Evidence(
                    uri=ref,
                    sha256=fingerprint(
                        {
                            k: str(v) if hasattr(v, "isoformat") else v
                            for k, v in fields.items()
                        }
                    ),
                )
                records.append(Record(ref=ref, fields=fields, evidence=item))
            result = Records(rows=tuple(records))
            self.evidence.extend(r.evidence for r in records)
            status = "succeeded"
            return result
        finally:
            self.calls.append(
                ToolCall(
                    tool=Identity(name=name if known else "denied", version="1"),
                    status=status,
                    arguments_digest=fingerprint(str(arguments)),
                )
            )
