import operator
from collections.abc import Callable
from contextlib import closing
from pathlib import Path
from typing import Annotated, Any, TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send, interrupt
from pydantic import TypeAdapter, ValidationError

from intelligence.agents.runtime import Boundary, execute
from intelligence.agents.schema import Result, Run, fingerprint
from intelligence.core.contracts import Usage
from intelligence.providers.base import ProviderError
from intelligence.providers.operational import Adapter, Settings
from intelligence.tools.host import Host, Query

from .accounting import charge, overrun, receipt, reserve, room
from .aggregate import summarize, verified
from .contracts import (
    Assignment,
    Decision,
    Failure,
    Frame,
    Handoff,
    Order,
    Progress,
    Receipt,
    Review,
    Revision,
    Status,
)
from .guard import Guard
from .journal import Journal, Uncertain
from .supervisor import build, check_handoff, planning_prompt, validate


class Channels(TypedDict, total=False):
    frame: str
    slot: str
    done: Annotated[list[str], operator.add]


type Factory = Callable[[Settings], Adapter]


def tick(s: Frame, n: int = 1, **changes: Any) -> Frame:
    return s.model_copy(
        update={
            "consumed": s.consumed.model_copy(update={"steps": s.consumed.steps + n}),
            **changes,
        }
    )


def review_digest(s: Frame, reasons: tuple[str, ...], action: str) -> str:
    return fingerprint(
        [s.model_dump(mode="json", exclude={"review", "status"}), reasons, action]
    )


def require_review(s: Frame, *reasons: str) -> Frame:
    action = (
        "close_budget"
        if s.exhausted
        else "finalize_review"
        if len(s.progress) == len(s.scope.permitted)
        else "continue_analysis"
    )
    r = Review.model_validate(
        {
            "workflow_id": s.identity.workflow_id,
            "binding": review_digest(s, reasons, action),
            "action": action,
            "reasons": reasons,
        }
    )
    return s.model_copy(update={"status": "awaiting_human_review", "review": r})


def budget_stop(s: Frame, why: str) -> Frame:
    return require_review(s.model_copy(update={"exhausted": why}), "budget:" + why)


def terminal(s: Frame) -> Frame:
    status: Status = "completed"
    if s.scope.missing or s.failures:
        status = (
            "partially_completed"
            if any(p.status == "succeeded" for p in s.progress)
            else "failed"
        )
    return s.model_copy(update={"status": status})


def accept(s: Frame, decision: Decision) -> Frame:
    r = s.review
    if (
        not r
        or (decision.binding, decision.workflow_id) != (r.binding, r.workflow_id)
        or review_digest(s, r.reasons, r.action) != r.binding
        or decision.timestamp < s.identity.started
        or any(d.binding == decision.binding for d in s.decisions)
    ):
        raise PermissionError("stale decision")
    status: Status = (
        "cancelled"
        if decision.decision == "reject"
        else "budget_exhausted"
        if s.exhausted
        else "running"
    )
    updated = s.model_copy(
        update={"status": status, "review": None, "decisions": (*s.decisions, decision)}
    )
    return (
        terminal(updated)
        if status == "running" and len(s.progress) == len(s.scope.permitted)
        else updated
    )


class Engine:
    def __init__(
        self,
        folder: Path,
        journal: Journal,
        factory: Factory = Adapter,
        knowledge: Path | None = None,
        *,
        partition: str = "development",
        boundary: Boundary | None = None,
    ):
        self.boundary = boundary
        self.partition = partition
        self.knowledge = knowledge
        self.folder = folder
        self.journal = journal
        self.factory = factory

    def emit(self, node: str, s: Frame) -> Channels:
        self.journal.event(
            node,
            status=s.status,
            step=s.consumed.steps,
            consumed=s.consumed.model_dump(),
            reserved=[a.model_dump(mode="json") for a in s.reserved],
        )
        return {"frame": s.model_dump_json()}

    def assisted(self, s: Frame) -> Receipt:
        key = "planner"
        saved = self.journal.claim(key)
        if saved:
            return Receipt.model_validate_json(saved)
        adapter = self.factory(s.request.provider)
        mode = (
            "simulated"
            if adapter.settings.provider == "mock"
            else "fixture"
            if adapter.fixture
            else "live"
        )
        try:
            response = adapter.generate(planning_prompt(s.scope, adapter))
            if (
                set(response.output) != {"order"}
                or response.model.provider != adapter.settings.provider
            ):
                raise ValueError("invalid planner response")
            order = TypeAdapter(Order).validate_python(response.output["order"])
            r = Receipt.model_validate(
                {
                    "model": response.model,
                    "mode": mode,
                    "attempts": 1,
                    "usage": response.usage,
                    "route": order,
                }
            )
        except (ProviderError, ValidationError, ValueError) as exc:
            reason = (
                exc.failure.category
                if isinstance(exc, ProviderError)
                else "invalid_output"
            )
            r = Receipt.model_validate(
                {
                    "model": adapter.settings.identity,
                    "mode": mode,
                    "attempts": 1,
                    "usage": Usage(
                        input_tokens=0,
                        output_tokens=0,
                        latency_ms=0,
                        estimated_micro_usd=0,
                    ),
                    "failure": Failure(category=reason),
                }
            )
        self.journal.event(
            "planning_request",
            model=r.model.model_dump(),
            mode=r.mode,
            usage=r.usage.model_dump(),
            route=r.route,
            failure=r.failure.category if r.failure else None,
        )
        self.journal.finish(key, r)
        return r

    def plan(self, state: Channels) -> Channels:
        s = tick(Frame.model_validate_json(state["frame"]), status="planning")
        if self.journal.cancelled:
            return self.emit("cancel", s.model_copy(update={"status": "cancelled"}))
        order: Order = "policy_first"
        if s.request.assisted:
            if why := room(s, planner=True):
                return self.emit("plan", budget_stop(s, why))
            try:
                r = self.assisted(s)
            except Uncertain:
                return self.emit(
                    "plan",
                    s.model_copy(
                        update={
                            "status": "failed",
                            "failures": (Failure(category="uncertain_planner"),),
                        }
                    ),
                )
            s = s.model_copy(
                update={"planner": r, "consumed": charge(s.consumed, r, True)}
            )
            if r.failure or not r.route:
                return self.emit(
                    "plan",
                    s.model_copy(
                        update={
                            "status": "failed",
                            "failures": (
                                r.failure or Failure(category="invalid_output"),
                            ),
                        }
                    ),
                )
            order = r.route
        plan = build(s.scope, order)
        validate(s.scope, plan)
        s = s.model_copy(update={"plan": plan})
        if why := overrun(s):
            return self.emit("plan", budget_stop(s, why))
        if s.scope.missing:
            s = require_review(s, "missing capabilities: " + ",".join(s.scope.missing))
        return self.emit("plan", s)

    def schedule(self, state: Channels) -> Channels:
        s = Frame.model_validate_json(state["frame"])
        if self.journal.cancelled:
            return self.emit("cancel", s.model_copy(update={"status": "cancelled"}))
        if not s.plan:
            raise ValueError("missing plan")
        validate(s.scope, s.plan)
        if s.consumed.steps + 3 > s.request.budget.steps:
            return self.emit("schedule", budget_stop(s, "steps"))
        s = tick(s, status="running")
        assert s.plan
        done = {p.task: p for p in s.progress}
        priority = {r.task for r in s.revisions if r.reason == "additional_analysis"}
        for idx, a in sorted(
            enumerate(s.plan.assignments), key=lambda pair: pair[1].task not in priority
        ):
            if a.task in done or any(t not in done for t in a.requires):
                continue
            if any(done[t].status != "succeeded" for t in a.requires):
                blocked = Progress(
                    task=a.task, agent=a.agent, case=a.case, status="blocked"
                )
                s = s.model_copy(
                    update={
                        "progress": (*s.progress, blocked),
                        "failures": (
                            *s.failures,
                            Failure(task=a.task, category="blocked_dependency"),
                        ),
                        "revisions": (
                            *s.revisions,
                            Revision(
                                number=len(s.revisions) + 1,
                                reason="blocked_dependency",
                                task=a.task,
                            ),
                        ),
                    }
                )
                continue
            why = "depth" if a.requires and s.request.budget.depth < 2 else room(s)
            if why:
                if s.reserved:
                    break
                return self.emit("schedule", budget_stop(s, why))
            s = s.model_copy(update={"reserved": (*s.reserved, reserve(s, idx))})
            if len(s.reserved) == s.request.budget.concurrency:
                break
        if not s.reserved:
            if len(s.progress) != len(s.scope.permitted):
                raise ValueError("no eligible transition")
            s = terminal(s)
        return self.emit("schedule", s)

    def authorize_worker(self, s: Frame, a: Assignment) -> None:
        if not s.plan:
            raise ValueError("no plan")
        validate(s.scope, s.plan)
        if a not in s.plan.assignments or any(p.task == a.task for p in s.progress):
            raise PermissionError("delegation denied")
        incoming = [h for h in s.handoffs if h.target_task == a.task]
        if sorted(h.source_task for h in incoming) != sorted(a.requires):
            raise PermissionError("unexpected handoff")
        for parent in a.requires:
            p = next(
                p for p in s.progress if p.task == parent and p.status == "succeeded"
            )
            run = verified(s, p, self.journal)
            h = next(
                h
                for h in s.handoffs
                if h.target_task == a.task and h.source_task == parent
            )
            check_handoff(
                s,
                a,
                h,
                Result.model_validate(run.execution.output),
                run.execution.run_id,
            )
            expected_reason = (
                "additional_analysis"
                if h.findings or Result.model_validate(run.execution.output).uncertainty
                else "dependency"
            )
            if (
                h.evidence != run.execution.evidence
                or p.case != a.case
                or h.timestamp != run.finished
                or h.reason != expected_reason
            ):
                raise PermissionError("unbound evidence")

    def worker(self, state: Channels) -> Channels:
        s = Frame.model_validate_json(state["frame"])
        key = state["slot"]
        alloc = next(item for item in s.reserved if str(item.task) == key)
        a = next(item for item in s.scope.permitted if item.task == alloc.task)
        self.authorize_worker(s, a)
        if (self.journal.cancelled or overrun(s)) and not self.journal.has_intent(key):
            return {"done": ["stopped/" + key]}
        try:
            cached = self.journal.claim(key)
        except Uncertain:
            self.journal.event("unresolved_intent", task=key)
            return {"done": [key]}
        if cached is not None:
            self.journal.run(a.task)
            self.journal.event("reconciled", task=key)
            return {"done": [key]}
        self.journal.event("worker_start", task=key, agent=a.agent, case=a.case)
        cfg = s.request.provider.model_copy(
            update={"requests": alloc.requests, "retries": alloc.retries}
        )
        with closing(Host(self.folder, partition=self.partition)) as host:
            if host.digest != s.identity.scope_digest or host.describe_task(a.task) != (
                a.case,
                a.agent,
            ):
                raise PermissionError("scope changed")
            if self.journal.cancelled or overrun(s):
                self.journal.event("dispatch_stopped", task=key)
                return {"done": ["stopped/" + key]}
            run = execute(
                host,
                Query(task_id=a.task, workflow=a.agent),
                Guard(self.factory(cfg), s, a, self.journal),
                self.knowledge,
                s.identity.workflow_id,
                s.identity.knowledge_index,
                boundary=self.boundary,
            )
        self.journal.finish(key, run)
        return {"done": [key]}

    def collect(self, state: Channels) -> Channels:
        s = tick(Frame.model_validate_json(state["frame"]), 2)
        if not s.plan:
            raise ValueError("no plan")
        pending = []
        for alloc in s.reserved:
            a = next(item for item in s.scope.permitted if item.task == alloc.task)
            if "stopped/" + str(a.task) in state["done"]:
                continue
            if state["done"].count(str(a.task)) != 1:
                raise ValueError("incomplete barrier")
            try:
                run = self.journal.run(a.task)
            except Uncertain:
                s = s.model_copy(update={"unsettled": (*s.unsettled, alloc)})
                reason = "uncertain_provider_effect"
                pending.append(reason)
                p = Progress(
                    task=a.task, agent=a.agent, case=a.case, status="uncertain"
                )
                s = s.model_copy(
                    update={
                        "progress": (*s.progress, p),
                        "failures": (
                            *s.failures,
                            Failure(task=a.task, category=reason),
                        ),
                        "exhausted": "unreconciled_reservation",
                    }
                )
                continue
            s = self.record(s, a, run, pending)
        current = {item.task for item in s.reserved}
        s = s.model_copy(update={"reserved": ()})
        if self.journal.cancelled:
            return self.emit("cancel", s.model_copy(update={"status": "cancelled"}))
        if current.intersection(summarize(s, self.journal).conflicts):
            pending.append("conflicting evidence")
        if why := s.exhausted or overrun(s):
            s = budget_stop(s, why)
        elif pending:
            s = require_review(s, *sorted(set(pending)))
        elif len(s.progress) == len(s.scope.permitted):
            s = terminal(s)
        return self.emit("collect", s)

    def record(self, s: Frame, a: Assignment, run: Run, pending: list[str]) -> Frame:
        e = run.execution
        p = Progress(
            task=a.task,
            case=a.case,
            agent=a.agent,
            status="failed" if e.error else "succeeded",
            execution=e.run_id,
            latency_ms=e.usage.latency_ms,
        )
        verified(s, p, self.journal)
        r = receipt(run)
        self.journal.event(
            "worker_result",
            agent=a.agent,
            task=a.task,
            child=e.run_id,
            status=p.status,
            model=e.model.model_dump(),
            mode=run.mode,
            usage=e.usage.model_dump(),
            failure=e.error.category if e.error else None,
        )
        for i, category in enumerate(run.provider_errors[: run.retries]):
            self.journal.event(
                "retry", child=e.run_id, attempt=i + 2, category=category
            )
        s = s.model_copy(
            update={"progress": (*s.progress, p), "consumed": charge(s.consumed, r)}
        )
        if r.failure:
            pending.append("failed:" + str(a.task))
            return s.model_copy(update={"failures": (*s.failures, r.failure)})
        result = Result.model_validate(e.output)
        if result.knowledge:
            trace = result.knowledge.trace
            self.journal.event(
                "retrieval",
                child=e.run_id,
                request=trace.request,
                index=trace.index,
                candidates=trace.candidates,
                context_bytes=trace.selected_bytes,
                latency_ms=trace.elapsed_ms,
                citations=len(trace.citations),
                abstain=trace.abstain,
            )
        if (
            result.uncertainty
            or result.severity == "high"
            or (result.severity == "medium" and s.request.threshold == "medium")
        ):
            pending.append(
                f"{a.agent}/{a.task}: {result.uncertainty or result.severity}"
            )
        for target in s.scope.permitted:
            if a.task not in target.requires:
                continue
            follow = bool(result.findings or result.uncertainty)
            if follow:
                s = s.model_copy(
                    update={
                        "revisions": (
                            *s.revisions,
                            Revision(
                                number=len(s.revisions) + 1,
                                reason="additional_analysis",
                                task=target.task,
                            ),
                        )
                    }
                )
            h = Handoff(
                workflow_id=s.identity.workflow_id,
                execution=e.run_id,
                origin=a.agent,
                receiver=target.agent,
                source_task=a.task,
                target_task=target.task,
                case=a.case,
                findings=tuple(f.classification for f in result.findings),
                evidence=e.evidence,
                reason="additional_analysis" if follow else "dependency",
                requested=target.agent,
                timestamp=run.finished,
            )
            self.journal.event(
                "handoff",
                source=a.task,
                target=target.task,
                child=e.run_id,
                reason=h.reason,
            )
            s = s.model_copy(update={"handoffs": (*s.handoffs, h)})
        return s

    def review(self, state: Channels) -> Channels:
        s = Frame.model_validate_json(state["frame"])
        if not s.review:
            raise ValueError("no pending decision")
        decision = Decision.model_validate(interrupt(s.review.model_dump(mode="json")))
        updated = accept(s, decision)
        self.journal.event(
            "human_decision", decision=decision.decision, binding=decision.binding
        )
        return self.emit("decision", updated)

    @staticmethod
    def route(state: Channels) -> str | list[Send]:
        s = Frame.model_validate_json(state["frame"])
        if s.review:
            return "review"
        if s.status not in ("running", "planning"):
            return END
        if s.reserved:
            return [
                Send("worker", {"frame": state["frame"], "slot": str(item.task)})
                for item in s.reserved
            ]
        return "schedule"

    def compile(self, saver: SqliteSaver) -> Any:
        g = StateGraph(Channels)
        g.add_node("plan", self.plan)
        g.add_node("schedule", self.schedule)
        g.add_node("worker", self.worker)
        g.add_node("collect", self.collect)
        g.add_node("review", self.review)
        g.add_edge(START, "plan")
        for name in ("plan", "schedule", "collect", "review"):
            g.add_conditional_edges(name, self.route)
        g.add_edge("worker", "collect")
        return g.compile(checkpointer=saver)
