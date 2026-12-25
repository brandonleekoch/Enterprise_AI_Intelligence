"""Fixed aggregate tools. No user-defined computations or source locations."""

from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import NamedTuple

from intelligence.retrieval.models import DEPT

from .contracts import Advice, Answer, Catalog, Cell, Plan, Scope, Source, Tool
from .planning import plan_for


class ToolSpec(NamedTuple):
    purpose: str
    limit: int
    permission: str = "brief"
    inputs: type[Scope] = Scope
    output: type[Cell] = Cell


TOOLS: dict[Tool, ToolSpec] = {
    "operations": ToolSpec("Execution volumes and timing", 40),
    "evaluation": ToolSpec("Independent outcomes and evidence", 80),
    "finance": ToolSpec("Quality-adjusted task economics", 56),
    "monitor": ToolSpec("Historical support and sustained shifts", 16),
    "comparison": ToolSpec("Matched cohort estimates", 16),
    "forecast": ToolSpec("Approved illustrative scenarios", 24),
    "governance": ToolSpec("Current restrictions and service indicators", 32),
}


class Missing(ValueError):
    pass


def period(src: Source, s: Scope) -> bool:
    for arm in src.period.split(" vs "):
        start, end = map(date.fromisoformat, arm.split(".."))
        if (s.start and start < s.start) or (s.end and end > s.end):
            return False
    return True


def subjects(scope: Scope) -> set[str]:
    return {
        k
        for k, v in DEPT.items()
        if (not scope.agent or k == scope.agent)
        and (not scope.department or v == scope.department)
    }


def select(
    plan: Plan,
    catalog: Catalog,
    at: datetime,
    days: int,
    attempted: list[Tool] | None = None,
) -> tuple[Cell, ...]:
    if plan != plan_for(plan.intent, plan.scope, plan.briefing) or not plan.tools:
        raise PermissionError("invalid plan")
    s = plan.scope
    roles = subjects(s)
    if not roles or s.model not in (None, "ops-sim-v1"):
        raise Missing(
            "No approved data for that model or department and agent combination."
        )
    if plan.intent == "scenario" and (
        s.agent or s.department or s.workflow or s.cohort or s.model or s.start or s.end
    ):
        raise Missing(
            "Only the unfiltered enterprise scenario has approved assumptions. Reset the scope."
        )
    if plan.intent == "compare" and (s.agent or s.workflow or s.department):
        raise Missing("Matched comparisons are published at portfolio level only.")
    if s.against and plan.intent != "compare":
        raise Missing("Request a comparison to supply a second configuration.")
    selected = []
    for tool in plan.tools:
        if attempted is not None:
            attempted.append(tool)
        spec = TOOLS[tool]
        batch: str
        if tool in ("governance", "forecast"):
            batch = tool
        elif tool == "comparison":
            batch = f"{s.cohort}+{s.against}"
        else:
            batch = s.cohort or "baseline"
        if batch not in catalog.rows:
            raise Missing(
                "No compatible approved report. Populations and unmatched configurations cannot be compared."
            )
        data = catalog.rows[batch]
        matches = []
        for cell in data:
            if cell.tool != tool:
                continue
            src = catalog.sources[cell.source]
            if tool not in ("governance", "forecast"):
                if not period(src, s) or (
                    s.workflow and f" / {s.workflow} / " not in src.configuration
                ):
                    continue
                if (
                    tool != "comparison"
                    and cell.subject not in roles
                    and (
                        s.agent
                        or s.department
                        or (
                            cell.subject != "portfolio"
                            and not cell.subject.endswith(" workflows")
                        )
                    )
                ):
                    continue
            elif (
                tool == "governance"
                and cell.subject != "enterprise"
                and cell.subject not in roles
            ):
                continue
            if src.as_of > at + timedelta(minutes=1) or at - src.as_of > timedelta(
                days=days
            ):
                raise Missing(
                    "Evidence is stale or future-dated. Request a fresh approved report."
                )
            matches.append(cell)
        if not matches or len(matches) > spec.limit:
            raise Missing(
                "No complete approved aggregate fits these filters and resource limits."
            )
        selected.extend(matches)
    return tuple(selected)


def number(c: Cell) -> Decimal:
    return Decimal(str(c.value))


def highlights(plan: Plan, cells: tuple[Cell, ...]) -> tuple[str, ...]:
    # Rankings use one dimension at a time and never rank parents against children.
    metrics = {
        "operations": ["mean_latency", "volume"],
        "weakness": ["critical_count", "mean_score"],
        "value": ["capacity_value", "cost_per_productive"],
        "capacity": ["net_capacity"],
        "investment": ["critical_count", "capacity_value"],
        "cost": ["operating_cost", "cost_per_productive"],
        "compare": [
            "latency_difference",
            "accuracy_difference",
            "unit_cost_difference",
        ],
        "scenario": ["roi", "largest_npv_driver"],
        "deployment": ["deployment_blocks"],
        "trend": ["trend_status"],
        "risk": ["critical_count", "open_incidents"],
        "drivers": ["critical_count", "accuracy", "cost_per_productive"],
    }.get(plan.intent, ["mean_score", "critical_count", "capacity_value"])
    refs = [
        c.ref
        for c in cells
        if c.metric == "deployment_blocks" and "critical_evaluation" in str(c.value)
    ]
    for metric in metrics:
        eligible = [c for c in cells if c.metric == metric and c.value is not None]
        if metric in (
            "mean_score",
            "capacity_value",
            "mean_latency",
            "net_capacity",
            "operating_cost",
            "cost_per_productive",
            "critical_count",
        ):
            agents = [c for c in eligible if c.subject in DEPT]
            if agents:
                extreme = (min if metric == "mean_score" else max)(
                    number(c) for c in agents
                )
                ties = [c for c in agents if number(c) == extreme]
                portfolio = [c for c in eligible if c.subject == "portfolio"]
                eligible = (
                    portfolio
                    if len(ties) == len(agents)
                    and portfolio
                    and metric in ("critical_count", "mean_score")
                    else portfolio + ties
                )
        refs.extend(c.ref for c in eligible)
    return tuple(dict.fromkeys(refs))


def recommend(cells: tuple[Cell, ...]) -> tuple[Advice, ...]:
    out: list[Advice] = []

    def suggest(c: Cell, action: str, risk: str, owner: str, level: int = 1) -> None:
        out.append(
            Advice(
                priority=("critical", "high", "normal")[level],
                subject=c.subject,
                action=action,
                risk=risk,
                owner=owner,
                limitation="Advisory only. Validate independently before changing operations.",
                evidence=(c.ref,),
            )
        )

    for c in cells:
        if c.metric == "deployment_blocks" and "critical_evaluation" in str(c.value):
            suggest(
                c,
                "Hold deployment and investigate the independent failure.",
                "Unresolved critical control defect",
                "Governance administrator",
                0,
            )
        if c.metric == "critical_incidents" and c.value:
            suggest(
                c,
                "Escalate open critical incidents.",
                "Active incident",
                "Incident owner",
                0,
            )
        if c.metric == "deployment_blocks" and "excessive_cost" in str(c.value):
            suggest(
                c,
                "Review overhead and exception handling before further investment.",
                "Unit cost policy signal",
                "Financial analyst",
            )
        if c.metric == "sustained_changes" and c.value:
            suggest(
                c,
                "Investigate sustained shifts and task mix.",
                "Operational drift",
                "Independent evaluator",
            )
        if (
            c.metric == "deployment_blocks"
            and c.value != "none"
            and "critical_evaluation" not in str(c.value)
        ):
            suggest(
                c,
                "Defer deployment until the listed restrictions are resolved.",
                "Deployment restrictions",
                "Business owner",
            )
    for role in DEPT:
        values_for_role = {c.metric: c for c in cells if c.subject == role}
        block = values_for_role.get("deployment_blocks")
        capacity = values_for_role.get("capacity_value")
        score = values_for_role.get("mean_score")
        cost = values_for_role.get("cost_per_productive")
        if (
            block
            and capacity
            and "critical_evaluation" in str(block.value)
            and capacity.value is not None
            and number(capacity) > 0
        ):
            out.insert(
                0,
                Advice(
                    priority="critical",
                    subject=role,
                    owner="Governance administrator",
                    action="Keep deployment on hold despite modeled capacity. Independently retest the control.",
                    risk="Critical failure overrides potential benefit",
                    evidence=(block.ref, capacity.ref),
                    limitation="The registry may include other cohorts. No realized savings.",
                ),
            )
        if (
            block
            and "excessive_cost" in str(block.value)
            and score
            and score.value is not None
            and cost
            and cost.value is not None
            and number(score) < 100
        ):
            out.append(
                Advice(
                    priority="high",
                    subject=role,
                    owner="Financial analyst",
                    action="Separate exception handling from model expense and repeat the evaluation.",
                    risk="Cost signal and imperfect evaluation",
                    evidence=(block.ref, score.ref, cost.ref),
                    limitation="The cost signal may come from a different cohort. No causal attribution.",
                )
            )
    if not any(a.priority == "critical" for a in out):
        for c in cells:
            if (
                c.metric
                in ("critically_blocked_agents", "critical_workflows", "critical_count")
                and c.value
            ):
                suggest(
                    c,
                    "Investigate critical evaluations before expansion.",
                    "Critical failure",
                    "Governance administrator",
                    0,
                )
                break
    insufficient = next((c for c in cells if c.value == "insufficient_data"), None)
    if insufficient:
        suggest(
            insufficient,
            "Collect more independent cases across reporting periods.",
            "Insufficient support",
            "Independent evaluator",
            2,
        )
    delta = next(
        (
            c
            for c in cells
            if c.metric == "unit_cost_difference"
            and c.value is not None
            and number(c) > 0
        ),
        None,
    )
    if delta:
        suggest(
            delta,
            "Test cost drivers with matched workload and review requirements.",
            "Higher modeled cost per productive task",
            "Financial analyst",
        )
    values = [
        c
        for c in cells
        if c.subject in DEPT
        and c.metric == "capacity_value"
        and c.value is not None
        and number(c) > 0
    ]
    if values and not any(a.priority == "critical" for a in out):
        suggest(
            max(values, key=number),
            "Test whether modeled capacity can be realized under controlled conditions.",
            "Unverified realization",
            "Business owner",
            2,
        )
    if not out and cells:
        suggest(
            cells[0],
            "Confirm scope and reproduce the finding before acting.",
            "Synthetic evidence only",
            "Independent evaluator",
            2,
        )
    grouped: dict[str, Advice] = {}
    for item in out:
        previous = grouped.get(item.action)
        grouped[item.action] = (
            item
            if not previous
            else previous.model_copy(
                update={
                    "subject": ", ".join(
                        dict.fromkeys([*previous.subject.split(", "), item.subject])
                    ),
                    "evidence": previous.evidence + item.evidence,
                }
            )
        )
    return tuple(
        sorted(
            grouped.values(),
            key=lambda a: ("critical", "high", "normal").index(a.priority),
        )
    )


def verify(answer: Answer, catalog: Catalog, at: datetime, days: int) -> None:
    expected = select(answer.plan, catalog, at, days)
    if (
        answer.claims != expected
        or answer.sources != {c.source: catalog.sources[c.source] for c in expected}
        or answer.recommendations != recommend(expected)
        or answer.highlights != highlights(answer.plan, expected)
    ):
        raise ValueError("unsupported claim or evidence")
