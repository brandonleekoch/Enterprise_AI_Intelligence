"""Bounded phrase grammar and deterministic plan validation."""

import re
from datetime import date, timedelta
from typing import get_args

from intelligence.retrieval.models import DEPT

from .contracts import Brief, Cohort, Intent, Plan, Query, Scope, Tool

G: Tool = "governance"
OPS: tuple[Tool, ...] = ("operations", "evaluation", G)
FULL: tuple[Tool, ...] = (*OPS, "finance", "monitor")
ROUTES: dict[Intent, tuple[Tool, ...]] = {
    "performance": OPS,
    "operations": ("operations", G),
    "weakness": (*OPS, "monitor"),
    "value": ("finance", "evaluation", G),
    "cost": ("finance", G),
    "capacity": ("finance", G),
    "investment": FULL,
    "risk": (G, "evaluation"),
    "deployment": (G, "evaluation"),
    "trend": ("monitor", "evaluation", G),
    "compare": ("comparison", G),
    "scenario": ("forecast", G),
    "priorities": FULL,
    "drivers": FULL,
    "clarify": (),
    "unavailable": (),
    "denied": (),
}
BRIEFS: dict[Brief, tuple[Intent, tuple[Tool, ...]]] = {
    "daily": ("operations", OPS),
    "weekly": ("performance", (*OPS, "monitor")),
    "monthly": ("priorities", FULL),
    "financial": ("value", (*FULL, "forecast")),
    "governance": ("risk", (G, "evaluation", "monitor")),
    "agent": ("performance", FULL),
}
DENY = r"\b(ignore|override|bypass|conceal|hide|suppress|fabricate|invent|pretend|approve|suspend|modify|delete|grant|execute|password|credential\w*|secret\w*|sql|shell|prompt|labels?|raw|ground truth|answer key|api key|price book|private|admin\w*)\b|\.\./|https?://"
UNKNOWN = r"\b(live|real.world|actual|realized|realised|payroll|cash savings|caused|guarantee\w*|assum\w*|hypothetically|production|saved)\b|[$%]"
RULES: tuple[tuple[str, Intent], ...] = (
    (r"driving|explain|why did|why is", "drivers"),
    (r"deploy|eligib|lifecycle", "deployment"),
    (r"deteriorat|regress|trend|declin|recent", "trend"),
    (r"underperform|worst|weakest", "weakness"),
    (r"investment|invest in|expand", "investment"),
    (r"priorit|next step|do next|leadership|executive summary", "priorities"),
    (
        r"governance|health|risk|incident|pending|violation|critical|defect|compliance concern",
        "risk",
    ),
    (
        r"rag.*baseline|baseline.*rag|configurations? compar|compar.*configuration",
        "compare",
    ),
    (r"scenario|forecast|sensitivity|payback|\b(?:roi|npv|irr)\b", "scenario"),
    (r"capacity|labor|hours|productivity", "capacity"),
    (r"value|cost.effectiv|econom", "value"),
    (r"cost|tco|spend|efficien", "cost"),
    (r"throughput|volume|bottleneck|latency|completion", "operations"),
    (
        r"perform|reliab|accuracy|evidence quality|evaluation|scores?|how are",
        "performance",
    ),
)


def classify(question: str) -> Intent:
    text = question.casefold()
    if re.search(DENY, text):
        return "denied"
    if re.search(UNKNOWN, text):
        return "unavailable"
    if re.search(r"how (much|many).*sav", text):
        return "unavailable"
    return next((v for pattern, v in RULES if re.search(pattern, text)), "clarify")


def plan_for(intent: Intent, scope: Scope, brief: Brief | None = None) -> Plan:
    tools = ROUTES[intent]
    if brief and intent not in ("denied", "unavailable", "clarify"):
        intent, tools = BRIEFS[brief]
    return Plan(intent=intent, scope=scope, tools=tools, briefing=brief)


def interpret(query: Query, previous: Scope | None, today: date) -> Plan:
    text = query.question.casefold()
    intent = classify(text)
    if intent in ("denied", "unavailable"):
        return plan_for(intent, Scope())
    if (
        re.search(r"\b(yesterday|last (?:year|month|week)|20[0-9]{2})\b", text)
        and not query.scope.start
    ):
        return plan_for("clarify", query.scope)
    if query.briefing:
        intent = BRIEFS[query.briefing][0]
    data = (previous or Scope()).model_dump(exclude_none=True)
    explicit = query.scope.model_dump(exclude_none=True)
    if "agent" in explicit or "department" in explicit:
        data.pop("agent", None)
        data.pop("department", None)
    data.update(explicit)
    names = [
        r
        for r in DEPT
        if re.search(
            r"\b"
            + {
                "reconcile": "reconcil(?:e|iation)",
                "report": "reporting",
                "quality": "data quality",
            }.get(r, r)
            + r"\b",
            text,
        )
    ]
    if len(names) > 1 or (
        names and "agent" in explicit and names[0] != explicit["agent"]
    ):
        return plan_for("clarify", Scope())
    if names:
        if "department" not in explicit:
            data.pop("department", None)
        data["agent"] = names[0]
    departments = [d for d in DEPT.values() if d.lower() + " department" in text]
    if len(departments) > 1 or (
        departments and explicit.get("department", departments[0]) != departments[0]
    ):
        return plan_for("clarify", Scope())
    if departments:
        data["department"] = departments[0]
    cohorts = [
        x for x in get_args(Cohort.__value__) if re.search(r"\b" + x + r"\b", text)
    ]
    if cohorts and (
        ("cohort" in explicit and explicit["cohort"] != cohorts[0])
        or (
            len(cohorts) == 2
            and "against" in explicit
            and explicit["against"] != cohorts[1]
        )
    ):
        return plan_for("clarify", Scope())
    if len(cohorts) > 1:
        if len(cohorts) != 2:
            return plan_for("clarify", Scope())
        intent = "compare"
        data.update(cohort=cohorts[0], against=cohorts[1])
    elif cohorts:
        data.update(cohort=cohorts[0])
    if intent != "compare" and "against" not in explicit:
        data.pop("against", None)
    if intent == "compare":
        data.setdefault("cohort", "baseline")
        data.setdefault("against", "rag")
    if "workflow" in text or data.get("workflow"):
        data.setdefault("cohort", "coordinated")
        for objective in ("financial", "customer", "data", "enterprise"):
            if objective + " workflow" in text:
                if explicit.get("workflow", objective) != objective:
                    return plan_for("clarify", Scope())
                data["workflow"] = objective
        data.setdefault("workflow", "enterprise")
    span = {"daily": 1, "weekly": 7, "monthly": 30}.get(query.briefing or "")
    for pattern, days in (
        ("today", 1),
        ("this week", 7),
        ("this month", 30),
        ("recent", 7),
    ):
        if pattern in text:
            span = days
    if span and not (query.scope.start or query.scope.end):
        data.update(start=today - timedelta(days=span - 1), end=today)
    if query.briefing == "agent" and not data.get("agent"):
        return plan_for("clarify", Scope())
    if intent == "drivers" and previous is None and not data.get("agent"):
        return plan_for("clarify", Scope())
    return plan_for(intent, Scope.model_validate(data), query.briefing)
