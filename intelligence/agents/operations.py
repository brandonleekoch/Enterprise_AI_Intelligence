"""Independent read-only analysis over minimized business records."""

from collections import defaultdict
from typing import Any

from intelligence.agents.schema import Analysis, Finding, Issue, Workflow
from intelligence.core.contracts import Payload
from intelligence.tools.host import Record, Records

POLICY = "policies/OPS-1"
type Bundle = dict[str, Records]


def integer(value: Any) -> int:
    if type(value) is not int:
        raise ValueError("expected integer")
    return int(value)


class Review:
    def __init__(self, data: Bundle):
        self.data = data
        self.issues: list[Finding] = []
        self.metrics: Payload = {}
        self.unknown: str | None = None
        self.conflict = False
        self.urgent = False

    def rows(self, name: str) -> tuple[Record, ...]:
        return self.data[name].rows

    def add(
        self,
        code: Issue,
        actual: object,
        expected: object,
        action: str,
        *refs: str,
        delta: int | None = None,
        high: bool = False,
    ) -> None:
        self.issues.append(
            Finding(
                classification=code,
                observed=str(actual),
                expected=str(expected),
                action=action,
                sources=tuple(dict.fromkeys((*refs, POLICY))),
                discrepancy_cents=delta,
                severity="high" if high else "medium",
            )
        )

    def finish(self, summary: str, *actions: str) -> Analysis:
        if self.conflict:
            options = [
                "resolve conflict with reviewer",
                "request independent confirmation",
            ]
        elif self.unknown:
            options = ["request missing evidence", "refer to human reviewer"]
        elif self.issues:
            options = [issue.action for issue in self.issues] + [
                "investigate with case owner"
            ]
        elif self.urgent:
            options = ["route to on-call support", "request urgent service review"]
        else:
            options = list(actions)
        return Analysis(
            findings=tuple(self.issues),
            metrics=self.metrics,
            summary=summary,
            uncertainty=self.unknown,
            conflict=self.conflict,
            urgent=self.urgent,
            options=tuple(dict.fromkeys(options)),
        )

    def invoice(self) -> Analysis:
        orders = self.rows("orders")
        bills = self.rows("invoices")
        if len(orders) != 1 or len(bills) != 2:
            self.unknown = "Incomplete purchase bundle"
            return self.finish("Request the order and both billing records.")
        order = orders[0]
        po = order.fields
        seen: dict[tuple[int, str], str] = {}
        units = 0
        gross = 0
        for bill in bills:
            b = bill.fields
            refs = (order.ref, bill.ref)
            key = (b["vendor_id"], b["invoice_no"])
            if key in seen:
                self.add(
                    "duplicate",
                    "reused invoice number",
                    "unique per supplier",
                    "verify original bill",
                    seen[key],
                    bill.ref,
                )
            seen[key] = bill.ref
            if (b["order_id"], b["vendor_id"]) != (po["id"], po["vendor_id"]):
                self.add(
                    "order",
                    "unmatched order or supplier",
                    "same supplier and order",
                    "request purchase link",
                    *refs,
                )
            qty = integer(b["quantity"])
            price = integer(b["unit_cents"])
            total = integer(b["total_cents"])
            gross += total
            units += qty
            if price != po["unit_cents"]:
                self.add(
                    "price",
                    price,
                    po["unit_cents"],
                    "review contract price",
                    *refs,
                    delta=qty * (price - integer(po["unit_cents"])),
                )
            delta = total - qty * price
            if delta:
                self.add(
                    "total",
                    total,
                    qty * price,
                    "recalculate extended amount",
                    *refs,
                    delta=delta,
                    high=abs(delta) >= 1000000,
                )
            if b["terms"] != po["terms"]:
                self.add(
                    "terms", b["terms"], po["terms"], "verify payment terms", *refs
                )
        if units != po["quantity"]:
            self.add(
                "quantity",
                units,
                po["quantity"],
                "verify delivered units",
                order.ref,
                *(b.ref for b in bills),
                delta=(units - integer(po["quantity"])) * integer(po["unit_cents"]),
            )
        self.metrics = {
            "billed_cents": gross,
            "ordered_cents": integer(po["quantity"]) * integer(po["unit_cents"]),
            "units": units,
        }
        return self.finish(
            f"Reviewed {len(bills)} bills against one order. {len(self.issues)} exceptions.",
            "retain purchase match",
            "monitor settlement",
        )

    def reconcile(self) -> Analysis:
        invoices = {b.fields["id"]: b for b in self.rows("invoices")}
        payments = {p.fields["id"]: p for p in self.rows("payments")}
        journal = self.rows("transactions")
        net: dict[int, int] = defaultdict(int)
        legs: dict[int, list[str]] = defaultdict(list)
        seen: dict[int, str] = {}
        matched = set()
        posted = 0
        adjustments = 0
        if not invoices or not payments or not journal:
            self.unknown = "Settlement sources incomplete"
        for payment in payments.values():
            p = payment.fields
            key = p["bank_ref"]
            if key in seen:
                self.add(
                    "duplicate_payment",
                    "repeated bank reference",
                    "distinct settlement",
                    "review bank confirmation",
                    payment.ref,
                    seen[key],
                    high=True,
                )
            seen[key] = payment.ref
            if p["invoice_id"] not in invoices:
                self.unknown = "Invoice evidence missing"
                self.add(
                    "missing_invoice",
                    "unlinked payment",
                    "known invoice",
                    "request invoice",
                    payment.ref,
                )
            net[p["invoice_id"]] += integer(p["cents"]) - integer(p["adjustment_cents"])
            adjustments += p["adjustment_cents"]
            legs[p["invoice_id"]].append(payment.ref)
        for entry in journal:
            t = entry.fields
            posted += integer(t["amount_cents"])
            link = payments.get(t["payment_id"])
            if (
                not link
                or t["invoice_id"] not in invoices
                or link.fields["invoice_id"] != t["invoice_id"]
                or t["payment_id"] in matched
            ):
                self.unknown = "Posting lacks a unique matching payment or invoice"
                self.add(
                    "unmatched",
                    "unlinked posting",
                    "unique linked payment",
                    "investigate posting",
                    entry.ref,
                )
                continue
            matched.add(t["payment_id"])
            delta = t["amount_cents"] - integer(link.fields["cents"])
            if delta:
                self.add(
                    "amount",
                    t["amount_cents"],
                    link.fields["cents"],
                    "verify bank amount",
                    entry.ref,
                    link.ref,
                    delta=delta,
                )
        if len(matched) != len(payments):
            self.unknown = "Incomplete posting links"
        for key, bill in invoices.items():
            due = integer(bill.fields["total_cents"])
            if len(payments) < len(journal) and net[key] != due or not legs[key]:
                self.unknown = "Missing settlement evidence"
                self.add(
                    "missing_payment",
                    "incomplete ledger",
                    "all settlement legs",
                    "request settlement evidence",
                    bill.ref,
                    *legs[key],
                )
            elif net[key] != due and not self.unknown:
                self.add(
                    "amount",
                    net[key],
                    due,
                    "reconcile net payment",
                    bill.ref,
                    *legs[key],
                    delta=net[key] - due,
                )
        self.metrics = {
            "posted_cents": posted,
            "net_paid_cents": sum(net.values()),
            "adjustment_cents": adjustments,
            "matched": len(matched),
            "installment_invoices": sum(len(v) > 1 for v in legs.values()),
        }
        return self.finish(
            f"Matched {len(matched)} of {len(journal)} postings. Unresolved links do not establish loss.",
            "retain reconciliation",
            "monitor settlement",
        )

    def ticket(self, quality: bool) -> Analysis:
        tickets = self.rows("tickets")
        if len(tickets) != 1:
            self.unknown = "Ticket unavailable"
            return self.finish("Request a single intake record.")
        ticket = tickets[0]
        t = ticket.fields
        symptom = t.get("symptom")
        category = t.get("category")
        if not symptom or not category:
            self.unknown = "Incomplete intake"
            self.add(
                "missing",
                "absent field",
                "symptom and category",
                "request intake details",
                ticket.ref,
            )
        if (
            not isinstance(category, str)
            or category not in ("billing", "availability")
            or (
                symptom is not None
                and (
                    not isinstance(symptom, str) or symptom not in ("offline", "charge")
                )
            )
        ):
            self.add(
                "schema",
                "unsupported value or type",
                "OPS-1 enumeration",
                "review field types",
                ticket.ref,
            )
        expected = (
            "availability"
            if symptom == "offline"
            else "billing"
            if symptom == "charge"
            else "unknown"
        )
        if (
            expected != "unknown"
            and category in ("billing", "availability")
            and category != expected
        ):
            self.add(
                "inconsistent" if quality else "classification",
                category,
                expected,
                "review category",
                ticket.ref,
            )
        if t.get("prior_reference") and t["prior_reference"] == t["event_ref"]:
            self.add(
                "duplicate",
                "prior intake match",
                "distinct event",
                "review recurring incident",
                ticket.ref,
            )
        if quality:
            if type(t.get("customer_id")) is not int or not self.rows("customers"):
                self.add(
                    "relationship",
                    "unresolved customer",
                    "existing customer",
                    "verify customer link",
                    ticket.ref,
                    high=True,
                )
            return self.finish(
                f"Intake checks found {len(self.issues)} quality issues.",
                "retain validated fields",
                "schedule routine review",
            )
        policy = self.rows("policies")[0].fields
        # Deliberately never send free text or reference tokens to the model.
        if "billing or outage?" in t["body"].casefold():
            self.unknown = "Conflicting service and billing evidence"
            self.conflict = True
            self.add(
                "conflict",
                "multiple symptoms",
                "one confirmed issue",
                "clarify service impact",
                ticket.ref,
            )
        self.urgent = symptom == "offline"
        priority = (
            "urgent"
            if self.urgent
            else "standard"
            if expected != "unknown"
            else "unknown"
        )
        elapsed = int((t["responded_at"] - t["opened_at"]).total_seconds())
        limit = (
            integer(policy["urgent_hours" if self.urgent else "standard_hours"]) * 3600
        )
        if elapsed < 0:
            self.unknown = "Response predates intake"
        elif elapsed > limit:
            self.add("late", elapsed, limit, "review response delay", ticket.ref)
        self.metrics = {
            "category": expected,
            "priority": priority,
            "response_seconds": elapsed,
            "sla_seconds": limit,
        }
        return self.finish(
            f"{expected.capitalize()} intake, {priority} priority. {len(self.issues)} issues.",
            "retain routing",
            "monitor response",
        )

    def compliance(self) -> Analysis:
        threshold = integer(self.rows("policies")[0].fields["approval_cents"])
        required = 0
        if not self.rows("transactions"):
            self.unknown = "No approval evidence"
        for item in self.rows("transactions"):
            t = item.fields
            if integer(t["amount_cents"]) >= threshold:
                required += 1
                if t["approver"] != "manager":
                    self.add(
                        "unauthorized",
                        "manager absent",
                        "manager",
                        "investigate approval",
                        item.ref,
                        high=True,
                    )
            if t["receipt"] is not True:
                self.unknown = "Missing documentation"
                self.add(
                    "documentation", "missing", "receipt", "request receipt", item.ref
                )
            if t["register_status"] != "approved":
                self.conflict = True
                self.unknown = "Register conflicts with recorded signoff"
                self.add(
                    "conflict",
                    "register disagreement",
                    "consistent approvals",
                    "seek reviewer confirmation",
                    item.ref,
                )
        # A receipt cannot establish signing authority. Keep both findings.
        if not self.conflict and any(
            f.classification == "unauthorized" for f in self.issues
        ):
            self.unknown = None
        self.metrics = {"manager_required": required, "approval_cents": threshold}
        return self.finish(
            f"OPS-1 review identified {required} postings requiring manager approval.",
            "retain policy evidence",
            "schedule policy sampling",
        )

    def report(self) -> Analysis:
        history = sorted(self.rows("history"), key=lambda r: r.fields["queued_at"])
        errors = self.rows("qa")
        fixes = self.rows("corrections")
        n = len(history)
        complete = [
            r.fields for r in history if r.fields.get("completed_at") is not None
        ]
        if not n or len(complete) < n or len(fixes) > len(errors) or n < 2:
            self.unknown = "Incomplete manual history"
        duration = [integer(r["handling_minutes"]) for r in complete]
        trend = "insufficient history"
        if len(duration) >= 2:
            trend = (
                "longer"
                if duration[-1] > duration[0]
                else "shorter"
                if duration[-1] < duration[0]
                else "unchanged"
            )
        self.metrics = {
            "basis": "synthetic manual",
            "workload": n,
            "completed": len(complete),
            "minutes": sum(duration),
            "errors": len(errors),
            "fixes": len(fixes),
            "rework_minutes": sum(integer(f.fields["fix_minutes"]) for f in fixes),
            "completion_rate": len(complete) / n if n else None,
            "error_rate": len(errors) / n if n else None,
            "correction_rate": len(fixes) / n if n else None,
            "rework_rate": len(fixes) / len(errors) if errors else None,
            "on_time": sum(
                (r["completed_at"] - r["queued_at"]).total_seconds() <= 86400
                for r in complete
            ),
            "last_vs_first": trend,
        }
        return self.finish(
            f"Synthetic manual history. Completed {len(complete)} of {n}, {len(errors)} QA findings and {len(fixes)} corrections. Last versus first handling time — {trend}.",
            "review workload",
            "review quality mix",
        )


def analyze(workflow: Workflow, data: Bundle) -> Analysis:
    review = Review(data)
    if workflow == "invoice":
        return review.invoice()
    if workflow == "reconcile":
        return review.reconcile()
    if workflow in ("quality", "support"):
        return review.ticket(workflow == "quality")
    if workflow == "compliance":
        return review.compliance()
    return review.report()
