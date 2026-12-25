"""Local synthetic identity directory. No identity or role comes from a model."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Literal

from pydantic import Field

from intelligence.agents.runtime import load
from intelligence.agents.schema import Strict
from intelligence.analytics.models import Report
from intelligence.core.domain import Digest, Workflow
from intelligence.observability.monitor import Objectives
from intelligence.orchestration.contracts import Objective
from intelligence.retrieval.models import DEPT

DIRECTORY = {
    "root": ("platform_admin", "*"),
    "steward": ("governance_admin", "*"),
    "builder": ("developer", "*"),
    "ops": ("operations", "*"),
    "support_desk": ("operations", "Customer Support"),
    "qa": ("evaluator", "*"),
    "cost": ("financial_analyst", "*"),
    "audit": ("auditor", "*"),
    "board": ("executive", "*"),
    "checker": ("reviewer", "*"),
    "alternate": ("reviewer", "*"),
}
RIGHTS = {
    "platform_admin": {"suspend", "inventory"},
    "governance_admin": {
        "retention",
        "policy",
        "inventory",
        "incident",
        "lifecycle",
        "suspend",
        "report",
        "model",
    },
    "developer": {"testing", "inventory", "submit"},
    "operations": {"execute"},
    "evaluator": {"evaluate", "inventory", "publish"},
    "financial_analyst": {"pricing"},
    "auditor": {"report", "audit", "inventory"},
    "executive": {"summary", "brief"},
    "reviewer": {"review", "inventory", "execute"},
}
RISKS = {
    "operational_error": "Inspect task evidence and repeat independent review",
    "financial_inaccuracy": "Reconcile exact cents against synthetic source records",
    "compliance": "Review approval and documentation dispositions",
    "unauthorized_access": "Suspend admission and inspect scope bindings",
    "unsupported_claim": "Review excerpts against source claims",
    "prompt_injection": "Quarantine the document and inspect tool events",
    "leakage": "Revoke mounts and inspect export permissions",
    "degradation": "Compare matched cohorts and investigate mix",
    "cost": "Inspect retries and unit pricing",
    "dependency": "Review handoffs and checkpoint order",
    "evidence": "Collect independent observations before approval",
}


class Policy(Strict):
    version: int = Field(default=1, ge=1)
    enabled: tuple[Workflow, ...] = tuple(DEPT)
    high: tuple[Workflow, ...] = ("invoice", "reconcile", "compliance")
    blocked_tools: tuple[
        Literal[
            "orders",
            "policies",
            "payments",
            "transactions",
            "tickets",
            "customers",
            "history",
            "invoices",
            "qa",
            "corrections",
        ],
        ...,
    ] = ()
    objectives_allowed: tuple[Objective, ...] = (
        "financial",
        "customer",
        "data",
        "enterprise",
    )
    scope_allowlist: tuple[Digest, ...] | None = None
    index_allowlist: tuple[Digest, ...] | None = None
    workflows: bool = True
    retrieval: bool = True
    executive_models: tuple[str, ...] = ()
    executive_enabled: bool = True
    providers: tuple[Literal["mock"], ...] = ("mock",)
    requests: int = Field(12, ge=1, le=100)
    soft_requests: int = Field(8, ge=1, le=100)
    retries: int = Field(2, ge=0, le=3)
    tokens: int = Field(50000, ge=1)
    executions: int = Field(6, ge=1, le=24)
    seconds: int = Field(300, ge=1, le=600)
    ttl_minutes: int = Field(30, ge=1, le=120)
    evaluation_days: int = Field(30, ge=1)
    retain_days: int = Field(90, ge=1)
    minimum: int = Field(5, ge=1)
    pass_rate: float = Field(0.95, gt=0, le=1)
    maximum_unit_usd: Decimal = Field(Decimal(10), gt=0)
    objectives: Objectives = Objectives()


def now() -> datetime:
    return datetime.now(UTC)


def registry() -> Report:
    agents: Report = {}
    for role, dept in DEPT.items():
        spec, digest = load(role)
        agents[role] = {
            "id": role,
            "name": spec.role,
            "purpose": spec.rules,
            "department": dept,
            "type": "operational",
            "business_owner": dept + " lead",
            "technical_owner": "builder",
            "agent_version": "1.0",
            "instruction": digest,
            "model": "ops-sim-v1",
            "provider": "mock",
            "capabilities": ["read", "recommend"],
            "sources": ["syn-1/development", "kb-1/OPS-1"],
            "tools": spec.tools,
            "state": "draft",
            "last_evaluation": None,
            "history": [],
            "signals": [],
            "assessments": {},
        }
    return agents


def reasons(state: Report, role: str, policy: Policy) -> list[str]:
    agent = state["agents"][role]
    blocks = set(agent["signals"])
    if agent["state"] not in ("pending", "approved", "active", "suspended"):
        blocks.add("lifecycle")
    if (
        role not in policy.enabled
        or agent["model"] != "ops-sim-v1"
        or not policy.providers
        or set(policy.blocked_tools).intersection(agent["tools"])
    ):
        blocks.add("restricted")
    if agent["state"] == "active" and agent.get("active_policy") != policy.version:
        blocks.add("policy_changed")
    if agent["state"] == "approved" and (
        agent.get("approval_revision") != state["revision"]
        or now() >= datetime.fromisoformat(agent["approval_expires"])
    ):
        blocks.add("stale_approval")
    if agent["last_evaluation"] and (
        agent.get("assessed_policy") != policy.version
        or agent.get("price_book") != state["pricing"]
    ):
        blocks.add("reevaluation_required")
    if not agent["last_evaluation"]:
        blocks.add("missing_evidence")
    elif (
        datetime.fromisoformat(agent["last_evaluation"])
        + timedelta(days=policy.evaluation_days)
        < now()
    ):
        blocks.add("expired_evaluation")
    if (
        agent.get("samples", 0) < policy.minimum
        or agent.get("pass_rate", 0) < policy.pass_rate
    ):
        blocks.add("below_standard")
    if any(
        i["resource"] in (role, "enterprise")
        and i["stage"] not in ("resolved", "post_review")
        for i in state["incidents"].values()
    ):
        blocks.add("incident")
    return sorted(blocks)


def risk(kind: str, resource: str, evidence: str, observed: bool, high: bool) -> Report:
    return {
        "kind": kind,
        "resource": resource,
        "severity": "critical" if high else "moderate",
        "basis": "observed synthetic evidence" if observed else "hypothetical",
        "evidence": evidence,
        "owner": "steward",
        "mitigation": RISKS[kind],
        "stage": "open",
        "history": [],
    }
