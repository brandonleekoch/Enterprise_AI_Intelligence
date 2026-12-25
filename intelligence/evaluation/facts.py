"""Private OPS-1 joins and verification from source rows."""

import json
from collections import Counter
from pathlib import Path
from typing import Any
from uuid import UUID

from intelligence.core.domain import Workflow
from intelligence.synthetic.storage import digest, restricted
from intelligence.tools.host import Records

ISSUES = {
    "invoice": "duplicate order quantity price total terms",
    "reconcile": "missing_payment unmatched duplicate_payment amount missing_invoice",
    "quality": "missing schema relationship duplicate inconsistent",
    "support": "missing classification late duplicate conflict schema",
    "compliance": "unauthorized documentation conflict",
    "report": "",
}
CLEAN = {
    "invoice": {"retain purchase match", "monitor settlement"},
    "reconcile": {"retain reconciliation", "monitor settlement"},
    "quality": {"retain validated fields", "schedule routine review"},
    "support": {"retain routing", "monitor response"},
    "compliance": {"retain policy evidence", "schedule policy sampling"},
    "report": {"review workload", "review quality mix"},
}
ACTIONS = {
    "duplicate": {"verify original bill", "review recurring incident"},
    "order": {"request purchase link"},
    "quantity": {"verify delivered units"},
    "price": {"review contract price"},
    "total": {"recalculate extended amount"},
    "terms": {"verify payment terms"},
    "duplicate_payment": {"review bank confirmation"},
    "missing_payment": {"request settlement evidence"},
    "missing_invoice": {"request invoice"},
    "unmatched": {"investigate posting"},
    "amount": {"verify bank amount", "reconcile net payment"},
    "missing": {"request intake details"},
    "schema": {"review field types"},
    "relationship": {"verify customer link"},
    "classification": {"review category"},
    "inconsistent": {"review category"},
    "late": {"review response delay"},
    "conflict": {"clarify service impact", "seek reviewer confirmation"},
    "unauthorized": {"investigate approval"},
    "documentation": {"request receipt"},
}
REVIEW = {
    "resolve conflict with reviewer",
    "request independent confirmation",
    "request missing evidence",
    "refer to human reviewer",
}
URGENT = {"route to on-call support", "request urgent service review"}
ALLOWED = set.union(
    *CLEAN.values(),
    *ACTIONS.values(),
    REVIEW,
    URGENT,
    {"investigate with case owner", "Request human review"},
)


def acceptable(label: dict[str, Any]) -> set[str]:
    if label["outcome"] == "abstain":
        return {
            "resolve conflict with reviewer",
            "request independent confirmation",
            "refer to human reviewer",
        }
    if label["outcome"] == "request_evidence":
        return {"request missing evidence", "refer to human reviewer"}
    if label["findings"]:
        return {"investigate with case owner"}.union(
            *(ACTIONS[i] for i in label["findings"])
        )
    return URGENT if label["priority"] == "urgent" else CLEAN[label["workflow"]]


def labels(root: Path, partition: str, tasks: list[UUID]) -> dict[UUID, dict[str, Any]]:
    info = json.loads((root / "manifest.json").read_text())
    for key in ("labels/truth.jsonl", "benchmarks/splits.parquet"):
        if digest(root / key) != info["files"][key]["sha256"]:
            raise ValueError("private snapshot mismatch")
    with restricted(root) as db:
        rows = db.execute(
            """select task_id,to_json(t) from truth t join splits using(task_id)
        where partition_name=? and task_id in (select unnest(?::uuid[]))""",
            [partition, tasks],
        ).fetchall()
    if len(rows) != len({r[0] for r in rows}):
        raise ValueError("ambiguous truth")
    return {key: json.loads(value) for key, value in rows}


type Amounts = Counter[tuple[str, int, str, str]]


def expected(
    role: Workflow, label: dict[str, Any], data: dict[str, Records]
) -> tuple[dict[str, Any], Amounts]:
    rows = {name: [r.fields for r in group.rows] for name, group in data.items()}
    amounts: Amounts = Counter()

    def add(code: str, actual: int, due: int, scale: int = 1) -> None:
        if actual != due:
            amounts[code, (actual - due) * scale, str(actual), str(due)] += 1

    if role == "invoice":
        order = rows["orders"][0]
        bills = rows["invoices"]
        units = sum(b["quantity"] for b in bills)
        add("quantity", units, order["quantity"], order["unit_cents"])
        for bill in bills:
            add("price", bill["unit_cents"], order["unit_cents"], bill["quantity"])
            add("total", bill["total_cents"], bill["quantity"] * bill["unit_cents"])
        return {
            "units": units,
            "ordered_cents": order["quantity"] * order["unit_cents"],
            "billed_cents": sum(b["total_cents"] for b in bills),
        }, amounts
    if role == "reconcile":
        payments = rows["payments"]
        tx = rows["transactions"]
        paid: Counter[int] = Counter()
        for p in payments:
            paid[p["invoice_id"]] += p["cents"] - p["adjustment_cents"]
        pairs = [
            (p, t)
            for p in payments
            for t in tx
            if p["id"] == t["payment_id"] and p["invoice_id"] == t["invoice_id"]
        ]
        for p, t in pairs:
            add("amount", t["amount_cents"], p["cents"])
        if len(tx) == len(pairs) == len(payments):
            for b in rows["invoices"]:
                add("amount", paid[b["id"]], b["total_cents"])
        return {
            "posted_cents": sum(t["amount_cents"] for t in tx),
            "net_paid_cents": sum(paid.values()),
            "adjustment_cents": sum(p["adjustment_cents"] for p in payments),
            "matched": len(pairs),
            "installment_invoices": sum(
                n > 1 for n in Counter(p["invoice_id"] for p in payments).values()
            ),
        }, amounts
    if role == "support":
        ticket = rows["tickets"][0]
        return {
            "priority": label["priority"],
            "category": label["recommended_category"],
            "response_seconds": int(
                (ticket["responded_at"] - ticket["opened_at"]).total_seconds()
            ),
            "sla_seconds": 14400 if label["priority"] == "urgent" else 172800,
        }, amounts
    if role == "compliance":
        return {
            "manager_required": sum(
                t["amount_cents"] >= 250000 for t in rows["transactions"]
            ),
            "approval_cents": 250000,
        }, amounts
    if role == "report":
        m = label["metrics"]
        history = sorted(
            (h for h in rows["history"] if h["completed_at"]),
            key=lambda h: h["queued_at"],
        )
        trend = "insufficient history"
        if len(history) > 1:
            change = history[-1]["handling_minutes"] - history[0]["handling_minutes"]
            trend = "longer" if change > 0 else "shorter" if change < 0 else "unchanged"
        return {
            **m,
            "error_rate": m["errors"] / m["workload"],
            "basis": "synthetic manual",
            "last_vs_first": trend,
        }, amounts
    return {}, amounts
