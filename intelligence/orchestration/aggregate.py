from datetime import UTC, datetime
from uuid import UUID

from intelligence.agents.schema import Result, Run

from .accounting import receipt
from .contracts import Brief, Frame, Observation, Progress, Summary
from .journal import Journal
from .supervisor import OBJECTIVES


def verified(s: Frame, item: Progress, journal: Journal) -> Run:
    run = journal.run(item.task)
    if (
        run.workflow != item.agent
        or run.execution.run_id != item.execution
        or run.scope_sha256 != s.identity.scope_digest
        or run.manifest_sha256 != s.identity.manifest_digest
        or run.requested_model != s.request.provider.identity
    ):
        raise ValueError("invalid child provenance")
    return run


def summarize(s: Frame, journal: Journal, finished: datetime | None = None) -> Summary:
    observations: dict[tuple[object, ...], Observation] = {}
    conflicts: set[UUID] = set()
    missing = set()
    evidence = {}
    usage = [s.planner] if s.planner else []
    actions = []
    briefings = []
    seen: dict[tuple[object, ...], tuple[str, UUID]] = {}
    for p in sorted(s.progress, key=lambda item: (item.case, item.agent)):
        if not p.execution:
            missing.add(p.task)
            continue
        run = verified(s, p, journal)
        usage.append(receipt(run))
        e = run.execution
        evidence[str(e.run_id)] = e.evidence
        if e.output is None:
            missing.add(p.task)
            continue
        result = Result.model_validate(e.output)
        if result.knowledge:
            trace = result.knowledge.trace
            if (
                trace.workflow != s.identity.workflow_id
                or trace.index != s.identity.knowledge_index
            ):
                raise ValueError("wrong retrieval context")
        elif s.identity.knowledge_index:
            raise ValueError("missing retrieval context")
        briefings.append(
            Brief(
                knowledge=result.knowledge,
                task=p.task,
                case=p.case,
                agent=p.agent,
                execution=e.run_id,
                outcome=result.outcome,
                summary=result.summary,
                metrics=result.metrics,
                uncertainty=result.uncertainty,
            )
        )
        if result.outcome == "conflicting":
            conflicts.add(p.task)
        if result.uncertainty:
            missing.add(p.task)
        if result.escalate:
            actions.append(
                (
                    0 if result.severity == "high" or result.uncertainty else 1,
                    f"case {p.case} / {p.agent} / {result.recommendation.action}",
                )
            )
        for f in result.findings:
            refs = tuple(sorted(set(f.sources)))
            key: tuple[object, ...] = (p.case, f.classification, refs)
            if key in seen and seen[key][0] != f.expected:
                conflicts.update([p.task, seen[key][1]])
            seen[key] = (f.expected, p.task)
            key += (f.expected, f.observed, f.discrepancy_cents)
            previous = observations.get(key)
            ids = set(previous.executions if previous else ())
            ids.add(e.run_id)
            observations[key] = Observation(
                case=p.case,
                issue=f.classification,
                severity=f.severity,
                sources=refs,
                executions=tuple(sorted(ids)),
                observed=f.observed,
                expected=f.expected,
                delta_cents=f.discrepancy_cents,
                action=f.action,
            )
    completed = sum(p.status == "succeeded" for p in s.progress)
    cases = sorted({a.case for a in s.scope.permitted})
    return Summary(
        briefings=tuple(briefings),
        case_gaps={
            str(case): tuple(
                w
                for w in OBJECTIVES[s.request.objective]
                if all(a.case != case or a.agent != w for a in s.scope.permitted)
            )
            for case in cases
        },
        unreported_usage=bool(
            s.unsettled
            or any(f.category == "uncertain_planner" for f in s.failures)
            or (
                s.request.provider.provider != "mock"
                and (s.failures or s.consumed.retries)
            )
        ),
        identity=s.identity,
        objective=s.request.objective,
        status=s.status,
        participants=tuple(sorted({p.agent for p in s.progress if p.execution})),
        tasks=s.progress,
        pending=tuple(
            a.task
            for a in s.scope.permitted
            if all(p.task != a.task for p in s.progress)
        ),
        findings=tuple(observations.values()),
        conflicts=tuple(sorted(conflicts)),
        incomplete=tuple(sorted(missing)),
        missing=s.scope.missing,
        recommendations=tuple(dict.fromkeys(action for _, action in sorted(actions))),
        evidence=evidence,
        duration_ms=max(
            0,
            int(
                ((finished or datetime.now(UTC)) - s.identity.started).total_seconds()
                * 1000
            ),
        ),
        consumed=s.consumed,
        usage=tuple(usage),
        cost_basis="simulated"
        if s.request.provider.provider == "mock"
        else "unknown"
        if s.consumed.micro_usd is None
        else "configured",
        review=s.review,
        decisions=s.decisions,
        failures=s.failures,
        exhausted=s.exhausted,
        narrative=f"{completed} of {len(s.scope.permitted)} authorized tasks succeeded. {len(observations)} distinct observations across {len({p.case for p in s.progress})} cases. No independent correctness assessment.",
    )
