"""Deterministic authorization dominates all planner preferences."""

from typing import get_args
from uuid import UUID

from intelligence.agents.schema import Result, Workflow
from intelligence.providers.base import Request as Prompt
from intelligence.providers.operational import Adapter
from intelligence.tools.host import Host

from .contracts import (
    Assignment,
    Frame,
    Handoff,
    Objective,
    Order,
    Plan,
    Request,
    Scope,
)

OBJECTIVES: dict[Objective, tuple[Workflow, ...]] = {
    "financial": ("invoice", "reconcile", "compliance"),
    "data": ("quality", "report"),
    "customer": ("support", "quality", "report"),
    "enterprise": (
        "invoice",
        "reconcile",
        "support",
        "quality",
        "compliance",
        "report",
    ),
}
PREVIOUS: dict[Workflow, Workflow] = {
    "quality": "invoice",
    "compliance": "reconcile",
    "report": "support",
}


def authorize(host: Host, request: Request) -> Scope:
    allowed = OBJECTIVES[request.objective]
    tasks = request.tasks
    if not request.tasks:
        tasks = host.paired_selection(allowed)
    if len(set(tasks)) != len(tasks):
        raise PermissionError("repeated delegation")
    selected = {}
    for task in tasks:
        case, agent = host.describe_task(task)
        if agent not in allowed:
            raise PermissionError("unsupported capability for objective")
        selected[(case, agent)] = task
    if len(selected) != len(tasks):
        raise PermissionError("ambiguous case assignment")
    assignments = []
    for (case, agent), task in selected.items():
        parent = PREVIOUS.get(agent)
        ref = selected.get((case, parent)) if parent else None
        assignments.append(
            Assignment(
                task=task, agent=agent, case=case, requires=(ref,) if ref else ()
            )
        )
    return Scope(
        objective=request.objective,
        permitted=tuple(assignments),
        missing=tuple(a for a in allowed if all(x.agent != a for x in assignments)),
    )


def build(scope: Scope, order: Order = "policy_first") -> Plan:
    priority = (
        ["reconcile", "invoice", "support", "compliance", "quality", "report"]
        if order == "policy_first"
        else ["support", "invoice", "reconcile", "report", "quality", "compliance"]
    )
    return Plan(
        order=order,
        assignments=tuple(
            sorted(
                scope.permitted,
                key=lambda x: (priority.index(x.agent), x.case, str(x.task)),
            )
        ),
    )


def validate(scope: Scope, plan: Plan) -> None:
    if plan != build(scope, plan.order):
        raise PermissionError("plan does not match bound tasks and dependencies")


def planning_prompt(scope: Scope, provider: Adapter) -> Prompt:
    return Prompt(
        model=provider.settings.identity,
        prompt=f"Choose the topological review order for {scope.objective}. Permitted capabilities: "
        + ", ".join(a.agent for a in scope.permitted)
        + ". Use service_first for customer urgency or policy_first for financial controls. No permissions or extra tasks.",
        output_schema={
            "type": "object",
            "properties": {
                "order": {"type": "string", "enum": list(get_args(Order.__value__))}
            },
            "required": ["order"],
            "additionalProperties": False,
        },
    )


def check_handoff(
    frame: Frame, assignment: Assignment, message: Handoff, result: Result, run_id: UUID
) -> None:
    if (
        message.workflow_id != frame.identity.workflow_id
        or message.case != assignment.case
        or message.receiver != assignment.agent
        or message.requested != assignment.agent
        or message.target_task != assignment.task
        or message.source_task not in assignment.requires
        or message.origin != result.workflow
        or message.source_task != result.task_id
        or message.execution != run_id
        or message.findings != tuple(f.classification for f in result.findings)
        or tuple(e.uri for e in message.evidence) != result.evidence
    ):
        raise PermissionError("handoff does not match authorized evidence")
