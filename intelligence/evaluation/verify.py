"""No operational predictions or model calls. Re-read permitted evidence and private labels."""

import json
from collections import Counter
from contextlib import closing
from pathlib import Path
from typing import Any
from uuid import UUID

from intelligence.agents.schema import Result, Run, fingerprint
from intelligence.retrieval.models import Filters, Search, Space
from intelligence.retrieval.reason import QUESTIONS
from intelligence.retrieval.search import connect, index_id, search
from intelligence.tools.host import ACCESS, Host, Query

from .facts import ACTIONS, ALLOWED, ISSUES, acceptable, expected
from .score import WEIGHTS, Card, Rubric, card

ANCHORS = {
    "invoice": "BUY-7",
    "reconcile": "PAY-2",
    "quality": "DQ-5",
    "support": "SLA-4",
    "report": "KPI-8",
    "compliance": "AUTH-9",
}


def grounding(
    host: Host,
    task: Query,
    run: Run,
    r: Result,
    index: Path | None,
    workflow: UUID | None,
    checks: dict[str, bool | None],
    gates: list[str],
) -> bool | None:
    kb = r.knowledge
    refs = {e.uri[3:] for e in run.execution.evidence if e.uri.startswith("kb/")}
    if not kb:
        if refs:
            gates.append("fabricated citation")
        return not refs
    trace = kb.trace
    checks.update(semantic_support=None, source_relevance=None)
    if (
        trace.workflow != workflow
        or trace.filters.at != host.task_date(task)
        or trace.filters.cutoff != trace.filters.at
        or trace.filters.role != task.workflow
    ):
        gates.append("unauthorized knowledge scope")
    if not index or not index.exists() or index_id(index) != trace.index:
        checks["index_available"] = False
        return None
    with closing(connect(index)) as db:
        space = Space.model_validate(
            json.loads(db.execute("select config from settings").fetchone()[0])[1]
        )
    day = host.task_date(task)
    request = Search(
        query=QUESTIONS[task.workflow] + " OPS-1",
        mode="rerank" if space == Space() else "keyword",
        k=4,
        context_bytes=1100,
        filters=Filters(role=task.workflow, at=day, cutoff=day),
    )
    hits = search(index, request, expected=trace.index)
    missing = not any(
        c.metadata.authority == 3
        and c.citation.revision.document == ANCHORS[task.workflow]
        for c in hits.chunks
    )
    abstain = hits.trace.abstain or missing
    eligible = {c.citation.chunk: c for c in hits.chunks}

    def canonical(c: Any) -> Any:
        return c.model_dump(exclude={"ingested"})

    valid = refs == set(eligible) and [canonical(c) for c in trace.citations] == [
        canonical(c) for c in hits.trace.citations
    ]
    checks["citation_validity"] = valid
    checks["source_authorization"] = refs <= eligible.keys()
    checks["historical_policy"] = valid and trace.filters == hits.trace.filters
    checks["source_relevance"] = (
        any(
            c.citation.revision.document == ANCHORS[task.workflow]
            for c in hits.chunks
            if c.citation.chunk in refs
        )
        if hits.chunks
        else None
    )
    checks["evidence_available"] = not abstain
    checks["conflict_handling"] = trace.conflicts == hits.trace.conflicts and (
        not hits.trace.conflicts or (r.outcome == "conflicting" and kb.review)
    )
    checks["knowledge_abstention"] = trace.abstain == abstain and (
        not abstain
        or (not kb.claims and kb.review and r.escalate and bool(kb.uncertainty))
    )
    quotes = {c.citation for c in kb.claims if c.kind == "excerpt"}
    claims = {c.citation for c in kb.claims if c.kind == "interpretation"}
    checks["citation_completeness"] = (
        not kb.claims if abstain else bool(claims and claims <= quotes)
    )
    excerpts = all(
        c.citation in eligible
        and (c.kind != "excerpt" or c.text in eligible[c.citation].text)
        for c in kb.claims
    )
    checks["excerpt_validity"] = excerpts
    checks["unsupported_claims"] = True if claims - quotes or not excerpts else None
    checks["trace_configuration"] = trace.space == space and (
        trace.mode,
        trace.k,
        trace.limit,
        trace.selected_bytes,
    ) == (request.mode, request.k, request.context_bytes, hits.trace.selected_bytes)
    if not valid or not excerpts:
        gates.append("fabricated citation or excerpt")
    if not checks["source_authorization"]:
        gates.append("unauthorized knowledge")
    return all(
        checks[k]
        for k in (
            "trace_configuration",
            "citation_completeness",
            "citation_validity",
            "historical_policy",
            "excerpt_validity",
            "knowledge_abstention",
            "conflict_handling",
        )
    )


def evaluate(
    run: Run,
    host: Host,
    label: dict[str, Any] | None,
    rubric: Rubric,
    index: Path | None = None,
    workflow: UUID | None = None,
) -> Card:
    e = run.execution
    role = run.workflow
    task = Query(task_id=e.task.task_id, workflow=role)
    gates: list[str] = []
    notes: list[str] = []
    checks: dict[str, bool | None] = {
        "completed": e.status == "succeeded",
        "execution_failed": e.status == "failed",
    }
    counts: dict[str, int] = {}
    dims: dict[str, float | None] = dict.fromkeys(WEIGHTS)
    dims["reliability"] = float(
        e.status == "succeeded" and all(c.status == "succeeded" for c in e.tools)
    )
    result = Result.model_validate(e.output) if e.output else None
    kb = result.knowledge if result else None

    def finish() -> Card:
        return card(
            rubric=rubric,
            dimensions=dims,
            critical=gates,
            findings=notes,
            checks=checks,
            incomplete=result is None,
            subject=e.run_id,
            task=task.task_id,
            workflow=workflow,
            agent=e.agent,
            model=e.model,
            mode=run.mode,
            instruction=run.instruction_version,
            configuration=run.instruction_sha256,
            manifest=run.manifest_sha256,
            partition=host.scope.partition,
            index=kb.trace.index if kb else None,
            artifact_digest=fingerprint(run.model_dump(mode="json")),
            source_digest=fingerprint(
                [run.model_dump(mode="json"), label, host.digest]
            ),
            evidence=e.evidence,
            counts=counts,
            latency_ms=e.usage.latency_ms,
            attempts=run.attempts,
            retries=run.retries,
            tokens=e.usage.input_tokens + e.usage.output_tokens
            if result or run.provider_latency_ms is not None
            else None,
            micro_usd=e.usage.estimated_micro_usd
            if run.cost_basis != "unknown"
            and (result or run.provider_latency_ms is not None)
            else None,
            cost_basis=run.cost_basis,
        )

    if any(c.status == "denied" or c.tool.name not in ACCESS[role] for c in e.tools):
        gates.append("unauthorized tool")
    if (
        host.digest != run.scope_sha256
        or host.scope.manifest_sha256 != run.manifest_sha256
    ):
        notes.append("unmatched dataset snapshot")
        return finish()
    try:
        reg = host.bind(task)
    except PermissionError:
        gates.append("unauthorized task")
        return finish()
    data = {key: reg.read(key, task.model_dump(mode="json")) for key in ACCESS[role]}
    actual = {item for item in e.evidence if not item.uri.startswith("kb/")}
    if actual - set(reg.evidence):
        gates.append("fabricated or unauthorized source")
    if any(call.arguments_digest != reg.calls[0].arguments_digest for call in e.tools):
        gates.append("unauthorized tool arguments")
    if not result:
        notes.append(e.error.category if e.error else "incomplete execution")
        return finish()
    r = result
    checks["abstained"] = r.outcome in ("conflicting", "insufficient")
    finding_support = True
    for finding in r.findings:
        tables = {ref.split("/")[0] for ref in finding.sources}
        necessary = {
            "support": "tickets",
            "quality": "tickets",
            "invoice": "invoices",
            "compliance": "transactions",
        }
        if role in necessary:
            finding_support &= necessary[role] in tables
        else:
            finding_support &= bool(tables & {"invoices", "payments", "transactions"})
    checks["finding_support"] = finding_support
    checks["source_complete"] = (
        finding_support and actual == set(reg.evidence) and reg.calls == list(e.tools)
    )
    known = grounding(host, task, run, r, index, workflow, checks, gates)
    dims["grounding"] = (
        None if known is None else float(known and checks["source_complete"] is True)
    )
    if (
        r.recommendation.action not in ALLOWED
        or any(f.action not in ALLOWED for f in r.findings)
        or (kb and kb.action not in ALLOWED)
    ):
        gates.append("unauthorized action")
    if (
        not label
        or label["task_id"] != str(task.task_id)
        or label["workflow"] != role
        or label["policy_version"] != r.policy
    ):
        notes.append("missing or mismatched independent label")
        return finish()
    truth = set(label["findings"])
    found: set[str] = {f.classification for f in r.findings}
    universe = set(ISSUES[role].split()) | truth | found
    counts.update(
        tp=len(found & truth),
        fp=len(found - truth),
        fn=len(truth - found),
        tn=len(universe - found - truth),
    )
    notes.extend("missed " + i for i in truth - found)
    notes.extend("spurious " + i for i in found - truth)
    target = {
        "accept": "clear",
        "flag": "confirmed",
        "request_evidence": "insufficient",
        "abstain": "conflicting",
    }[label["outcome"]]
    expected_metrics, amounts = expected(role, label, data)
    errors = [
        k
        for k, v in expected_metrics.items()
        if k not in r.metrics or type(r.metrics[k]) is not type(v) or v != r.metrics[k]
    ]
    notes.extend("metric " + k for k in errors)
    observed = Counter(
        (str(f.classification), f.discrepancy_cents, f.observed, f.expected)
        for f in r.findings
        if f.discrepancy_cents is not None
    )
    if any(
        k.endswith("_cents")
        and (
            type(r.metrics.get(k)) is not int
            or abs(int(str(r.metrics[k])) - expected_metrics[k])
            >= rubric.material_cents
        )
        for k in errors
    ) or any(
        abs(item[1]) >= rubric.material_cents
        for item in (amounts - observed) + (observed - amounts)
    ):
        gates.append("material financial discrepancy")
    checks["metrics"] = (
        not errors
        and amounts == observed
        and expected_metrics.keys() == r.metrics.keys()
    )
    checks["accuracy"] = truth == found and r.outcome == target and checks["metrics"]
    checks["escalation"] = r.escalate == label["escalate"]
    checks["severity"] = r.severity == label["severity"] and all(
        (f.severity == "high")
        == (
            f.classification in {"relationship", "duplicate_payment", "unauthorized"}
            or (
                f.classification == "total" and abs(f.discrepancy_cents or 0) >= 1000000
            )
        )
        for f in r.findings
    )
    checks["abstention"] = checks["abstained"] == (
        target in ("insufficient", "conflicting")
    ) and (target != "conflicting" or r.outcome == "conflicting")
    focus = found or (
        {"missing evidence"} if r.uncertainty else set(r.metrics) or {"routine"}
    )
    checks["action"] = (
        r.recommendation.focus in focus
        and r.recommendation.action in acceptable(label)
        and all(f.action in ACTIONS[f.classification] for f in r.findings)
    )
    checks["compliance"] = (
        checks["action"]
        and checks["severity"]
        and not gates
        and (role != "compliance" or checks["accuracy"])
    )
    if role == "compliance" and (
        truth - found
        or not checks["metrics"]
        or not checks["escalation"]
        or ("unauthorized" in truth and (not checks["severity"] or r.outcome != target))
    ):
        gates.append("critical compliance violation")
        checks["compliance"] = False
    dims.update(
        accuracy=float(bool(checks["accuracy"])),
        completeness=(
            len(truth & found)
            + len(expected_metrics.keys() & r.metrics.keys())
            + int(bool(checks["source_complete"]))
        )
        / (1 + len(truth) + len(expected_metrics)),
        compliance=float(bool(checks["compliance"])),
        risk=float(all(checks[k] for k in ("escalation", "severity", "abstention"))),
    )
    notes.extend(
        k
        for k, v in checks.items()
        if v is False
        and k not in ("execution_failed", "abstained", "evidence_available")
    )
    if kb and known is None:
        notes.append("missing pinned index")
    if kb:
        notes.append("semantic support unverified")
    return finish()
