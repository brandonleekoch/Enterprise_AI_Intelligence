"""Independent Python adjudication from observable facts, without reference predictions."""

import json
from pathlib import Path
from typing import Any

from duckdb import DuckDBPyConnection

SOURCES = {
    "invoice": ["orders", "invoices"],
    "reconcile": ["invoices", "payments", "transactions"],
    "support": ["tickets", "policies"],
    "quality": ["tickets", "customers"],
    "compliance": ["transactions", "policies"],
    "report": ["history", "qa", "corrections"],
}


def adjudicate(x: dict[str, Any]) -> dict[str, Any]:
    workflow = x["workflow"]
    findings = []

    def check(issue: str, ok: bool) -> None:
        if not ok:
            findings.append(issue)

    priority = category = approval = metrics = None
    match workflow:
        case "invoice":
            check("duplicate", x["bills"] == x["numbers"])
            check("order", x["linked"])
            check("quantity", x["quantity"] == x["units"])
            check("price", not x["price_delta"])
            check("total", not x["total_delta"])
            check("terms", x["agreed"])
        case "reconcile":
            complete = x["entries"] == x["disbursements"]
            check("missing_payment", complete)
            check("unmatched", x["matches"] == x["entries"] == x["billed"])
            check("duplicate_payment", x["refs"] == x["disbursements"])
            check(
                "amount",
                not x["drift"] and (not complete or x["invoiced"] == x["net_paid"]),
            )
        case "support" | "quality":
            symptom = x["symptom"]
            check("missing", symptom is not None)
            expected = {"offline": "availability", "charge": "billing"}.get(symptom)
            if workflow == "support":
                category = expected or "unknown"
                priority = {"offline": "urgent", "charge": "standard"}.get(
                    symptom, "unknown"
                )
                check("classification", expected is None or x["category"] == expected)
                check(
                    "late",
                    x["seconds_open"] <= (14400 if priority == "urgent" else 172800),
                )
                check("duplicate", not x["repeated"])
                check("conflict", not x["body"].startswith("Billing or outage?"))
            else:
                check("schema", x["category"] in ("billing", "availability"))
                check("relationship", x["valid_customer"])
                check("duplicate", not x["repeated"])
                check(
                    "inconsistent",
                    (symptom, x["category"])
                    not in {("charge", "availability"), ("offline", "billing")},
                )
        case "compliance":
            approval = x["peak"] >= 250000
            check("unauthorized", x["unauthorized_amount"] < 250000)
            check("documentation", x["documented"])
            check("conflict", not x["disputed"])
        case "report":
            metrics = {
                k: x[k]
                for k in (
                    "workload",
                    "completed",
                    "errors",
                    "fixes",
                    "rework_minutes",
                    "on_time",
                )
            }
            metrics.update(
                minutes=x["effort"],
                completion_rate=x["completed"] / x["workload"],
                correction_rate=x["fixes"] / x["workload"],
                rework_rate=x["fixes"] / x["errors"] if x["errors"] else None,
            )
        case _:
            raise ValueError(workflow)
    issues = set(findings)
    outcome = "accept"
    if findings:
        outcome = "flag"
        if issues & {"documentation", "unmatched", "missing"} and issues.isdisjoint(
            {"unauthorized", "amount", "duplicate_payment"}
        ):
            outcome = "request_evidence"
        if "conflict" in issues:
            outcome = "abstain"
    uncertain = outcome in ("request_evidence", "abstain")
    high = bool(issues & {"duplicate_payment", "unauthorized", "relationship"}) or (
        "total" in issues and x["total_delta"] >= 1000000
    )
    return {
        "task_id": str(x["task_id"]),
        "workflow": workflow,
        "source_ids": [
            (
                f"customers/id/{x['customer_id']}"
                if name == "customers"
                else f"{name}/family/{x['f']}"
            )
            if name != "policies"
            else "policies/OPS-1"
            for name in SOURCES[workflow]
        ],
        "outcome": outcome,
        "findings": findings,
        "alternatives": ["human_review"] if uncertain else [],
        "classification": findings[0] if findings else "clean",
        "severity": "high" if high else "medium" if findings else "none",
        "required_evidence": SOURCES[workflow],
        "escalate": bool(findings) or priority == "urgent",
        "confidence": 0.5 if uncertain else 1.0,
        "uncertainty": outcome if uncertain else "none",
        "policy_version": x["policy_version"],
        "priority": priority,
        "recommended_category": category,
        "approval_required": approval,
        "metrics": metrics,
    }


# Each branch reads the physical source tables afresh. OPS-1 thresholds here are
# intentional independent constants, so unexpected policy drift fails validation.
EVIDENCE = """
with bills as (
  select i.f, count(*) bills, count(distinct i.invoice_no) numbers,
    sum(i.quantity) units,
    count(*) filter(i.unit_cents!=o.unit_cents) price_delta,
    sum(abs(i.total_cents-i.unit_cents*i.quantity)) total_delta,
    bool_and(i.order_id=o.f and i.vendor_id=o.vendor_id) linked,
    count(*) filter(i.terms!=o.terms)=0 agreed, sum(i.total_cents) invoiced
  from invoices i join orders o on o.f=i.f
  group by i.f
), transfers as (
  select f,count(*) disbursements,count(distinct bank_ref) refs,
    sum(cents)-sum(adjustment_cents) net_paid from payments group by f
), audit as (
  select f,count(*) entries,max(amount_cents) peak,
    coalesce(max(amount_cents) filter(approver!='manager'),0) unauthorized_amount,
    count(*) filter(not receipt)=0 documented,
    count(*) filter(register_status!='approved')>0 disputed
  from transactions group by f
), matched as (
  select p.f,count(*) matches,count(*) filter(t.amount_cents!=p.cents) drift
  from payments p join transactions t on p.id=t.payment_id and p.f=t.f and p.invoice_id=t.invoice_id group by p.f
), posted as (
  select t.f,count(*) billed from invoices i join transactions t on i.id=t.invoice_id and i.f=t.f group by t.f
), manual as (
  select f,count(*) workload,count(*) filter(completed_at is not null) completed,
    sum(handling_minutes) effort,count(*) filter(epoch(completed_at-queued_at)<=86400) on_time
  from history group by f
), reviews as (select f,count(*) errors from qa group by f),
  fixes_by_family as (select f,count(*) fixes,sum(fix_minutes) rework_minutes from corrections group by f)
select task_id,workflow,policy_version,f,orders.quantity,bills.* exclude(f),
  transfers.* exclude(f),audit.* exclude(f),matched.* exclude(f),billed,
  tickets.customer_id,customer_id in (select id from customers) valid_customer,
  symptom,category,body,prior_reference is not null and prior_reference=event_ref repeated,
  date_diff('second',opened_at,responded_at) seconds_open,
  manual.* exclude(f),coalesce(errors,0) errors,coalesce(fixes,0) fixes,coalesce(rework_minutes,0) rework_minutes
from tasks join orders using(f) join bills using(f)
join transfers using(f) join audit using(f) join matched using(f) join posted using(f)
join tickets using(f) join manual using(f) left join reviews using(f) left join fixes_by_family using(f)
order by task_id
"""


def write_labels(db: DuckDBPyConnection, path: Path) -> None:
    cursor = db.execute(EVIDENCE)
    names = [d[0] for d in cursor.description]
    with path.open("w") as out:
        while batch := cursor.fetchmany(2048):
            for row in batch:
                label = adjudicate(dict(zip(names, row, strict=True)))
                print(json.dumps(label, separators=(",", ":")), file=out)
