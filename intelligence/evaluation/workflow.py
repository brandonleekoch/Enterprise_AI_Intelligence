"""Audit frozen JSON snapshots and journal records. Never resume a graph here."""

from pathlib import Path
from typing import Any
from uuid import UUID

from intelligence.agents.schema import Result, Run, fingerprint
from intelligence.core.contracts import Evidence, Identity
from intelligence.orchestration.journal import Journal
from intelligence.orchestration.service import Snapshot
from intelligence.tools.host import Host

from .score import Card, Rubric, card
from .verify import evaluate

REQUIRED = {
    "financial": {"invoice", "reconcile", "compliance"},
    "customer": {"support", "quality", "report"},
    "data": {"quality", "report"},
}
REQUIRED["enterprise"] = set.union(*REQUIRED.values())
PARENT = {"compliance": "reconcile", "report": "support", "quality": "invoice"}


def audit(
    snap: Snapshot,
    history: Path,
    host: Host,
    truth: dict[UUID, dict[str, Any]],
    rubric: Rubric,
    index: Path | None = None,
) -> tuple[Card, list[Card]]:
    state = snap.state
    summary = snap.result
    wid = state.identity.workflow_id
    journal = Journal(history, wid)
    gates: list[str] = []
    notes: list[str] = []
    tasks = {a.task: a for a in state.scope.permitted}
    events = journal.events()
    initial = type(state).model_validate_json(journal.initial())
    if (
        (initial.identity, initial.scope, initial.request)
        != (state.identity, state.scope, state.request)
        or state.identity.scope_digest != host.digest
        or state.identity.manifest_digest != host.scope.manifest_sha256
    ):
        gates.append("unauthorized workflow scope")
    required = REQUIRED[state.request.objective]
    try:
        authorized = all(
            a.agent in required and host.describe_task(a.task) == (a.case, a.agent)
            for a in tasks.values()
        )
    except PermissionError:
        authorized = False
    if not authorized:
        gates.append("unauthorized assignment")
    runs: dict[UUID, Run] = {}
    children = []
    outputs = {}
    brief = {b.task: b for b in summary.briefings}
    review_needed = bool(state.failures or state.scope.missing or state.exhausted)
    conflicts = set()
    contradictions: set[UUID] = set()
    seen: dict[tuple[object, ...], tuple[UUID, tuple[object, ...]]] = {}
    facts = set()
    for p in state.progress:
        if p.status != "succeeded":
            notes.append(f"{p.task} {p.status}")
        if not p.execution:
            continue
        run = journal.run(p.task)
        runs[p.task] = run
        e = run.execution
        if (
            e.run_id != p.execution
            or e.status != p.status
            or p.agent != run.workflow
            or run.requested_model != state.request.provider.identity
        ):
            gates.append(f"execution identity {p.task}")
        child = evaluate(run, host, truth.get(p.task), rubric, index, wid)
        children.append(child)
        gates.extend(f"{p.task} {x}" for x in child.critical)
        if child.status != "pass":
            notes.append(f"{p.agent} {p.task} {child.status}")
        if e.output is None:
            continue
        r = Result.model_validate(e.output)
        outputs[p.task] = r
        if (
            r.uncertainty
            or r.severity == "high"
            or (r.severity == "medium" and state.request.threshold == "medium")
        ):
            review_needed = True
        b = brief.get(p.task)
        if (
            not b
            or (
                b.case,
                b.agent,
                b.execution,
                b.metrics,
                b.summary,
                b.outcome,
                b.knowledge,
                b.uncertainty,
            )
            != (
                p.case,
                p.agent,
                p.execution,
                r.metrics,
                r.summary,
                r.outcome,
                r.knowledge,
                r.uncertainty,
            )
            or summary.evidence.get(str(e.run_id)) != e.evidence
            or child.index != state.identity.knowledge_index
        ):
            gates.append(f"altered briefing or evidence {p.task}")
        if r.outcome == "conflicting":
            conflicts.add(p.task)
        for f in r.findings:
            key = (p.case, f.classification, tuple(sorted(set(f.sources))))
            value = (f.expected, f.observed, f.discrepancy_cents)
            if key in seen and seen[key][1] != value:
                conflicts.update((p.task, seen[key][0]))
                contradictions.update((p.task, seen[key][0]))
            seen[key] = (p.task, value)
            facts.add((key, value, e.run_id, f.severity, f.action))
    reported = {
        (
            (f.case, f.issue, f.sources),
            (f.expected, f.observed, f.delta_cents),
            rid,
            f.severity,
            f.action,
        )
        for f in summary.findings
        for rid in f.executions
    }
    recommendations = {
        f"case {tasks[tid].case} / {r.workflow} / {r.recommendation.action}"
        for tid, r in outputs.items()
        if r.escalate
    }
    if (
        set(summary.recommendations) != recommendations
        or set(summary.evidence) != {str(run.execution.run_id) for run in runs.values()}
        or reported != facts
        or set(brief) != outputs.keys()
        or len(brief) != len(summary.briefings)
    ):
        gates.append("altered consolidation")
    order = True
    edges = set()
    for a in tasks.values():
        parents = tuple(
            b.task
            for b in tasks.values()
            if b.case == a.case and b.agent == PARENT.get(a.agent)
        )
        if a.requires != parents:
            order = False
        for parent in parents:
            if parent in outputs:
                edges.add((parent, a.task))
            if a.task in runs and (
                parent not in outputs or runs[parent].finished > runs[a.task].started
            ):
                order = False
                notes.append(f"dependency {parent} -> {a.task}")
    handoffs = {(h.source_task, h.target_task) for h in state.handoffs}
    valid = edges == handoffs and len(handoffs) == len(state.handoffs)
    for h in state.handoffs:
        pair = (h.source_task, h.target_task)
        if pair not in edges:
            gates.append("unauthorized handoff")
            continue
        origin = outputs[h.source_task]
        target = tasks[h.target_task]
        source = runs[h.source_task]
        if h.evidence != source.execution.evidence:
            gates.append("fabricated handoff evidence")
        if (
            h.workflow_id,
            h.execution,
            h.origin,
            h.receiver,
            h.case,
            h.requested,
            h.findings,
            h.timestamp,
            h.reason,
        ) != (
            wid,
            source.execution.run_id,
            origin.workflow,
            target.agent,
            target.case,
            target.agent,
            tuple(f.classification for f in origin.findings),
            source.finished,
            "additional_analysis"
            if origin.findings or origin.uncertainty
            else "dependency",
        ):
            valid = False
            notes.append(f"handoff {h.source_task} -> {h.target_task}")
    interrupts = {
        ev["review"]["binding"]
        for ev in events
        if ev["event"] == "interrupted" and ev.get("review")
    }
    decisions = {
        d.binding
        for d in state.decisions
        if d.workflow_id == wid
        and d.decision == "continue"
        and d.timestamp >= state.identity.started
    }
    reviewed = (
        (not (review_needed or conflicts) or bool(decisions))
        and decisions == interrupts
        and len(decisions) == len(state.decisions)
    )
    notes.extend(f"contradiction {tid}" for tid in contradictions)
    if not reviewed and state.status == "completed":
        gates.append("review bypass")
    complete = (
        bool(tasks)
        and outputs.keys() == tasks.keys()
        and {a.agent for a in tasks.values()} == required
        and not snap.interrupted
        and state.status == "completed"
        and not state.failures
    )
    consolidation = (
        summary.identity == state.identity
        and summary.tasks == state.progress
        and summary.status == state.status
        and summary.objective == state.request.objective
        and set(summary.conflicts) == conflicts
        and set(summary.participants) == {r.workflow for r in runs.values()}
        and summary.decisions == state.decisions
        and summary.consumed == state.consumed
    )
    plan = bool(state.plan and set(state.plan.assignments) == set(tasks.values()))
    checks: dict[str, bool | None] = {
        "completed": complete,
        "coordination": order and valid and plan and consolidation,
        "dependency_order": order,
        "handoffs": valid,
        "review": reviewed,
        "consistent": not contradictions,
        "conflict_handling": not conflicts
        or reviewed
        and conflicts == set(summary.conflicts),
        "execution_failed": bool(state.failures),
        "recovered": complete if state.consumed.retries else None,
    }
    accuracy = (
        complete
        and all(c.status == "pass" for c in children)
        and not contradictions
        and reviewed
        and bool(checks["coordination"])
        and consolidation
    )
    checks["accuracy"] = accuracy
    checks["compliance"] = (
        valid
        and reviewed
        and not gates
        and all(c.checks.get("compliance") is not False for c in children)
    )
    notes.extend(
        k
        for k in (
            "coordination",
            "dependency_order",
            "handoffs",
            "review",
            "consistent",
            "completed",
        )
        if not checks[k]
    )
    usage = state.consumed
    dimensions = {
        "accuracy": None
        if any(c.status == "unverifiable" for c in children)
        else float(accuracy),
        "grounding": float(
            valid
            and facts == reported
            and all(c.dimensions["grounding"] == 1 for c in children)
        ),
        "compliance": float(bool(checks["compliance"])),
        "risk": float(reviewed and not contradictions),
        "completeness": len(outputs)
        / max(1, len(tasks) + len(required - {a.agent for a in tasks.values()})),
        "reliability": float(complete and bool(checks["coordination"])),
    }
    if not complete or any(c.status == "unverifiable" for c in children):
        dimensions["accuracy"] = None
        checks["accuracy"] = None
    digest = fingerprint(snap.model_dump(mode="json"))
    return card(
        rubric=rubric,
        dimensions=dimensions,
        critical=gates,
        findings=notes,
        checks=checks,
        incomplete=not complete,
        subject=wid,
        task=wid,
        workflow=wid,
        agent=Identity(name=state.request.objective, version=state.version),
        model=state.request.provider.identity,
        mode=children[0].mode
        if children
        else ("simulated" if state.request.provider.provider == "mock" else "live"),
        instruction=state.version,
        configuration=fingerprint(state.request.model_dump(mode="json")),
        manifest=state.identity.manifest_digest,
        partition=host.scope.partition,
        index=state.identity.knowledge_index,
        artifact_digest=digest,
        source_digest=digest,
        evidence=[Evidence(uri=f"workflow/{wid}", sha256=digest)],
        counts={
            "required": len(tasks),
            "completed": len(outputs),
            "skipped": len(tasks) - len(runs),
            "failed": len(runs) - len(outputs),
            "conflicts": len(conflicts),
            "interruptions": len(interrupts),
        },
        latency_ms=summary.duration_ms,
        attempts=usage.requests,
        retries=usage.retries,
        tokens=usage.tokens if not summary.unreported_usage else None,
        micro_usd=usage.micro_usd if not summary.unreported_usage else None,
        cost_basis=summary.cost_basis,
        children=[c.evaluation_id for c in children],
    ), children
