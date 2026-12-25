"""Privileged, read-only bridge from verified synthetic development histories."""

from decimal import Decimal
from pathlib import Path
from uuid import UUID

from intelligence.agents.schema import fingerprint
from intelligence.analytics.models import Policy as StatisticalPolicy
from intelligence.analytics.models import Report
from intelligence.analytics.monitor import monitor
from intelligence.analytics.source import load
from intelligence.finance.ledger import analyze
from intelligence.finance.model import Book
from intelligence.observability.monitor import trace

from .control import Control, require
from .policy import risk
from .store import Transaction


def signal(t: Transaction, role: str, code: str, evidence: str, kind: str) -> None:
    key = fingerprint([role, code, evidence])
    if key in t.state["risks"]:
        return
    if role in t.state["agents"]:
        active = t.state["agents"][role]["signals"]
        if code not in active:
            active.append(code)
    t.state["risks"][key] = risk(
        kind,
        role,
        evidence,
        True,
        code in ("critical_evaluation", "review_bypass", "unauthorized_access"),
    )
    t.log("alert", role, code, evidence=evidence, risk=key)


def assess(
    service: Control, actor: str, store: Path, keys: list[UUID], book: Book
) -> Report:
    require(keys and len(set(keys)) == len(keys), "duplicate_cohort")
    pricing = fingerprint(book.model_dump(mode="json"))
    with service._tx(actor, "evaluate", str(keys[0])) as t:
        require(t.state["pricing"] == pricing, "financial_configuration")
        facts: Report = {}
        rows = []
        batches = []
        costs: Report = {}
        economics: Report = {}
        for key in keys:
            info, observations = load(store, key, financial=facts)
            require(info["partition"] == "development", "partition")
            rows.extend(observations)
            batches.append(str(key))
            finance = analyze(store, key, book)
            enterprise = finance["enterprise"]
            economic = enterprise["economics"]
            economics[str(key)] = {
                "basis": "simulated USD under supplied book",
                "net_hours": str(enterprise["net_hours"]),
                "capacity_value": str(enterprise["capacity_value"]),
                "loaded_roi": str(economic["loaded_roi"])
                if economic and economic["loaded_roi"] is not None
                else None,
            }
            for row in finance["ledger"]:
                require(
                    row["evaluation"] in facts
                    and str(facts[row["evaluation"]]["card"].subject) == row["run"],
                    "finance_alignment",
                )
                costs[row["evaluation"]] = row["variable"]
        agents = [r for r in rows if r.level == "agent"]
        require(
            len(agents) == len(costs) and all(r.mode == "simulated" for r in agents),
            "incompatible",
        )
        stats = monitor(agents, StatisticalPolicy())
        report_id = fingerprint([batches, sorted(costs), pricing, t.policy.version])
        if report_id in t.state["reports"]:
            return dict(t.state["reports"][report_id])
        for r in rows:
            card = facts[r.id]["card"]
            t.log(
                "evaluation",
                r.role,
                r.status,
                evaluation=r.id,
                run=str(card.subject),
                workflow=r.workflow,
                assessment=report_id,
            )
            if r.level == "workflow":
                t.state["graphs"][r.workflow] = {
                    "status": r.status,
                    "interruptions": card.counts.get("interruptions"),
                    "duration_ms": card.latency_ms,
                    "evaluation": r.id,
                    "critical": bool(r.gates),
                }
                if card.checks.get("review") is not True:
                    for child in agents:
                        if child.workflow == r.workflow:
                            signal(t, child.role, "review_bypass", r.id, "dependency")
                    signal(t, "enterprise", "review_bypass", r.id, "dependency")
                if r.gates:
                    signal(t, "enterprise", "critical_evaluation", r.id, "dependency")
                continue
            a = t.state["agents"][r.role]
            run = facts[r.id]["execution_record"]
            data = trace(run, r.workflow, r.batch)
            data.update(
                evaluation=r.id,
                critical=bool(r.gates),
                quality=r.status == "pass" if r.status in ("pass", "fail") else None,
                assessment=report_id,
                completed=card.checks.get("completed"),
            )
            t.state["traces"][str(card.subject)] = data
            if (r.version, r.provider, r.model, run.instruction_sha256) != (
                a["agent_version"],
                a["provider"],
                a["model"],
                a["instruction"],
            ):
                signal(
                    t, r.role, "unapproved_configuration", r.id, "unauthorized_access"
                )
            if r.gates:
                signal(
                    t,
                    r.role,
                    "critical_evaluation",
                    r.id,
                    "compliance" if r.role == "compliance" else "operational_error",
                )
            if (
                r.status in ("unverifiable", "incomplete")
                or card.dimensions.get("grounding") != 1
            ):
                signal(t, r.role, "missing_evidence", r.id, "unsupported_claim")
            if any(tool.status == "denied" for tool in run.execution.tools) or any(
                "unauthorized" in gate for gate in r.gates
            ):
                signal(t, r.role, "unauthorized_access", r.id, "unauthorized_access")
            if r.index and (
                not t.policy.retrieval
                or (
                    t.policy.index_allowlist is not None
                    and r.index not in t.policy.index_allowlist
                )
            ):
                signal(t, r.role, "unapproved_knowledge", r.id, "unauthorized_access")
            if card.retries > t.policy.retries:
                signal(t, r.role, "excessive_retries", r.id, "cost")
            if costs[r.id] is None:
                signal(t, r.role, "missing_cost", r.id, "cost")
            elif costs[r.id] > t.policy.maximum_unit_usd:
                signal(t, r.role, "excessive_cost", r.id, "cost")
        for name, a in t.state["agents"].items():
            cohort = [r for r in agents if r.role == name]
            if not cohort:
                continue
            latest = max(r.processed for r in cohort).isoformat()
            if not a["last_evaluation"] or latest >= a["last_evaluation"]:
                a.update(
                    samples=len({r.task for r in cohort}),
                    pass_rate=sum(r.status == "pass" for r in cohort) / len(cohort),
                    last_evaluation=latest,
                    assessment=report_id,
                    assessed_policy=t.policy.version,
                    price_book=pricing,
                    assessed_index=cohort[0].index,
                    assessed_workflow=bool(cohort[0].workflow),
                    assessed_manifest=cohort[0].population,
                )
            a["assessments"][report_id] = [r.id for r in cohort]
            if len({r.task for r in cohort if r.values["compliance"] == 0}) >= 2:
                signal(t, name, "repeated_compliance", report_id, "compliance")
        for alert in stats["alerts"]:
            if "period" in alert:
                for role in alert["roles"]:
                    signal(t, role, "deterioration", alert["finding_id"], "degradation")
        result = {
            "assessment": report_id,
            "benchmarks": batches,
            "economics": economics,
            "pricing": pricing,
            "monitor": stats["status"],
            "alerts": [x["finding_id"] for x in stats["alerts"]],
            "evaluated": len(agents),
            "critical": [r.id for r in rows if r.gates],
            "mode": "simulated",
            "variable_usd": str(sum(costs.values(), Decimal(0)))
            if None not in costs.values()
            else None,
        }
        t.state["reports"][report_id] = result
        t.state["revision"] += 1
        t.log("assessment", "enterprise", "recorded", **result)
        return result
