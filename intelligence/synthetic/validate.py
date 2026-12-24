import json
from pathlib import Path

import duckdb
from duckdb import DuckDBPyConnection

from .config import SCALES, Config
from .storage import PRIVATE, TABLES, VERSION, digest, restricted


def verify_rows(db: DuckDBPyConnection, c: Config) -> None:
    def reject(reason: str, query: str) -> None:
        if db.execute(f"select 1 from ({query}) failures limit 1").fetchone():
            raise ValueError(reason)

    customers, vendors, staff, n, legs = SCALES[c.profile]
    for table, count in {
        "customers": customers,
        "vendors": vendors,
        "employees": staff,
        "orders": n,
        "transactions": n * legs,
        "tickets": n,
        "invoices": n * 2,
        "tasks": n * 2,
        "history": n * 2,
        "truth": n * 2,
        "decisions": n * 2,
        "splits": n * 2,
        "departments": 6,
        "products": 120,
        "policies": 1,
    }.items():
        reject(
            table + " volume", f"select count(*) from {table} having count(*)<>{count}"
        )
    for table in [*TABLES, *PRIVATE, "truth"]:
        key = {
            "history": "history_id",
            "qa": "history_id",
            "corrections": "history_id",
            "orders": "f",
            "ledger": "f",
            "policies": "version",
            "decisions": "task_id",
            "tasks": "task_id",
            "splits": "task_id",
            "truth": "task_id",
        }.get(table, "id")
        reject(
            table + " primary key",
            f"select {key} from {table} group by 1 having {key} is null or count(*)>1",
        )
        if table in TABLES:
            required = [
                col[0]
                for col in db.execute(f"describe {table}").fetchall()
                if col[0] not in ("prior_reference", "symptom")
            ]
            reject(
                table + " required fields",
                f"select * from {table} where "
                + " or ".join(f"{col} is null" for col in required),
            )
    reject(
        "ledger lineage",
        """select * from ledger left join orders using(f) left join vendors on vendor_id=id
        where orders.f is null or part<>cohort or (trap and part<>3)""",
    )
    reject(
        "case dependencies",
        """select * from tasks t left join policies p on p.version=t.policy_version
        left join (select f,max(posted_at) latest from transactions group by f) j using(f)
        left join (select f,min(issued_at) issued,count(*) bills from invoices group by f) b using(f)
        left join (select f,max(corrected_at) corrected from corrections group by f) c using(f)
        where p.version is null or latest is null or bills is null or bills<>2 or issued>latest
        or requested_at<latest or requested_at<corrected""",
    )
    reject(
        "order integrity",
        """select * from orders o left join vendors v on o.vendor_id=v.id left join products p on o.product_id=p.id
        where v.id is null or p.id is null or v.cohort<>p.cohort or o.unit_cents<>p.cents or o.terms<>v.terms or quantity<=0""",
    )
    reject(
        "invoice arithmetic or relationship",
        """select * from invoices i left join orders o using(f) left join ledger l using(f)
        where o.f is null or i.vendor_id<>o.vendor_id or issued_at<ordered_at or total_cents<=0
        or (i.order_id<>f)<>(coalesce(broken_po,false) and i.id%2=0)
        or (i.quantity*2<>o.quantity)<>(coalesce(excess,false) and i.id%2=0)
        or (i.unit_cents<>o.unit_cents)<>(coalesce(markup,false) and i.id%2=0)
        or (i.terms<>o.terms)<>(coalesce(bad_terms,false) and i.id%2=0)
        or (total_cents<>i.quantity*i.unit_cents)<>(coalesce(bad_total,false) and i.id%2=0)""",
    )
    reject(
        "payment link",
        """select * from payments p left join invoices i on p.invoice_id=i.id and p.f=i.f
        where i.id is null or paid_at<issued_at or cents<=0 or adjustment_cents not in (-50,0)""",
    )
    reject(
        "settlement",
        """with paid as (select invoice_id,sum(cents-adjustment_cents) net from payments group by 1)
        select * from invoices left join paid on id=invoice_id left join ledger using(f)
        where net is null or (total_cents<>net)<>(coalesce(missing_payment,false) and id%2=0)""",
    )
    reject(
        "posting",
        """select t.id from transactions t left join payments p on t.payment_id=p.id and p.invoice_id=t.invoice_id and p.f=t.f
        left join ledger l on l.f=t.f left join invoices i on t.invoice_id=i.id and t.f=i.f
        where i.id is null or t.posted_at<i.issued_at or t.posted_at<p.paid_at or amount_cents<=0
        or (p.id is null)<>(coalesce(unmatched or missing_payment,false) and t.invoice_id%2=0 and t.id%2=1)
        or (amount_cents<>p.cents)<>(coalesce(bad_amount,false) and t.invoice_id%2=0 and t.id%2=1)
        or receipt=coalesce(undocumented,false) or (register_status='denied')<>coalesce(conflict,false)
        or (approver='clerk')<>coalesce(unauthorized,false)""",
    )
    for table, key, flag in [
        ("invoices", "invoice_no", "dup_invoice"),
        ("payments", "bank_ref", "dup_payment"),
    ]:
        reject(
            "duplicate record",
            f"""select f from {table} left join ledger using(f) group by f
        having (count(distinct {key})<count(*))<>coalesce(bool_or({flag}),false)""",
        )
    reject(
        "ticket integrity",
        """select * from tickets t left join customers c on c.id=t.customer_id left join ledger using(f)
        where responded_at<opened_at or (c.id is null)<>coalesce(broken_customer,false)
        or (symptom is null)<>coalesce(missing_field or ambiguous,false)
        or (category not in ('billing','availability'))<>coalesce(bad_schema,false)
        or contains(body,'[fixture]')<>coalesce(trap,false)
        or contains(body,'or outage')<>coalesce(ambiguous,false)
        or (prior_reference is not null)<>coalesce(repeat_ticket,false)
        or (responded_at-opened_at>if(symptom='offline',4,48)*interval '1 hour')<>coalesce(late,false)
        or (symptom is not null and category<>'other' and (category='availability')<>(symptom='offline'))<>coalesce(bad_category,false)""",
    )
    reject(
        "manual chronology or cost",
        """select * from history h left join employees e on employee_id=e.id
        left join departments d on e.dept=d.id left join tasks using(f,history_id)
        where d.id is null or task_id is null or completed_at<queued_at or completed_at>requested_at
        or labor_cents<>(handling_minutes*rate_cents+30)//60""",
    )
    reject(
        "review genealogy",
        """select * from qa full join corrections using(f,history_id) left join history using(f,history_id)
        where completed_at is null or reviewed_at is null or reviewed_at<completed_at or corrected_at<reviewed_at
        or corrections.labor_cents<>(fix_minutes*rate_cents+30)//60""",
    )
    reject(
        "partition leakage",
        """select * from tasks t left join splits using(task_id,f) left join orders using(f)
        left join vendors v on v.id=vendor_id left join tickets s using(f) left join customers c on c.id=s.customer_id
        left join history using(history_id,f) left join employees e on e.id=employee_id
        where partition_name is null or v.id is null or s.id is null or e.id is null or c.cohort<>v.cohort or e.cohort<>v.cohort
        or partition_name<>['development','validation','held_out','adversarial'][v.cohort+1]
        or requested_at<responded_at or requested_at<ordered_at or requested_at<timestamp '2022-01-01'""",
    )
    reject(
        "chronology",
        f"""with periods as (select v.cohort,min(requested_at) first_at,max(requested_at) last_at
        from tasks join orders using(f) join vendors v on v.id=vendor_id group by 1)
        select * from periods a join periods b on a.cohort<b.cohort where a.last_at>=b.first_at
        or b.last_at>=timestamp '2022-01-01'+interval '{c.months} months'""",
    )
    reject(
        "decision disagreement",
        """select t.task_id from tasks t left join decisions d using(task_id,workflow)
        left join truth y using(task_id,workflow) where d.task_id is null or y.task_id is null or y.severity not in ('none','medium','high')
        or y.confidence is null or y.confidence not between 0 and 1 or y.classification is null
        or y.outcome is null or y.findings is null or y.escalate is null or y.source_ids is null
        or y.required_evidence is null or (t.workflow='report' and (d.metrics is null or y.metrics is null))
        or y.policy_version<>t.policy_version or len(y.required_evidence)=0 or len(y.source_ids)=0
        or (d.findings,d.outcome,d.escalate,d.priority,d.recommended_category,d.approval_required)
        is distinct from (y.findings,y.outcome,y.escalate,y.priority,y.recommended_category,y.approval_required)
        or (t.workflow='report' and not (json_contains(y.metrics,d.metrics) and json_contains(d.metrics,y.metrics)))""",
    )


def validate(root: Path) -> None:
    manifest = json.loads((root / "manifest.json").read_text())
    c = Config.model_validate(manifest["config"])
    expected = (
        {f"operational/{name}.parquet" for name in TABLES}
        | {f"{folder}/{name}.parquet" for name, folder in PRIVATE.items()}
        | {"labels/truth.jsonl"}
    )
    if (
        manifest["version"] != VERSION
        or manifest["duckdb"] != duckdb.__version__
        or set(manifest["files"]) != expected
    ):
        raise ValueError("unsupported or incomplete manifest")
    for key, info in manifest["files"].items():
        if digest(root / key) != info["sha256"]:
            raise ValueError(f"checksum mismatch {key}")
    with restricted(root) as db:
        for key, info in manifest["files"].items():
            table = Path(key).stem
            if (
                db.execute(f"select count(*) from {table}").fetchall()[0][0]
                != info["rows"]
            ):
                raise ValueError("row count")
            if "schema" in info and info["schema"] != {
                col[0]: col[1] for col in db.execute(f"describe {table}").fetchall()
            }:
                raise ValueError(f"schema mismatch {table} {info['schema']}")
        verify_rows(db, c)
