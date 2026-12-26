import json
import sqlite3
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter, sleep
from uuid import UUID, uuid4

import duckdb
from jsonschema import Draft202012Validator
from jsonschema import ValidationError as SchemaError
from pydantic import ValidationError

from intelligence.agents.operations import analyze
from intelligence.agents.schema import (
    Analysis,
    Instruction,
    Recommendation,
    Result,
    Run,
    Workflow,
    fingerprint,
    sha,
)
from intelligence.core.contracts import (
    Evidence,
    Execution,
    Identity,
    Payload,
    Task,
    Usage,
)
from intelligence.providers.base import ProviderError, Request
from intelligence.providers.operational import Adapter, failure
from intelligence.retrieval.reason import answer, augment, retrieve
from intelligence.tools.host import ACCESS, Host, Query


def load(workflow: Workflow) -> tuple[Instruction, str]:
    if workflow not in ACCESS:
        raise PermissionError("unsupported workflow")
    raw = (Path(__file__).parent / "instructions" / (workflow + ".json")).read_bytes()
    doc = Instruction.model_validate_json(raw)
    if doc.tools != ACCESS[workflow] or doc.workflow != workflow:
        raise ValueError("instruction and registry disagree")
    return doc, sha(raw)


def request_for(ins: Instruction, a: Analysis, provider: Adapter) -> Request:
    # Do not serialize provenance, arbitrary row text or customer identifiers.
    signals = [
        {
            "issue": f.classification,
            "severity": f.severity,
            "delta_cents": f.discrepancy_cents,
        }
        for f in a.findings
    ]
    focus: list[str] = list(
        dict.fromkeys(
            f.classification
            for f in sorted(a.findings, key=lambda f: f.severity != "high")
        )
    )
    if not focus:
        focus = (
            ["missing evidence"] if a.uncertainty else list(a.metrics) or ["routine"]
        )
    schema: Payload = {
        "type": "object",
        "additionalProperties": False,
        "required": ["action", "focus"],
        "properties": {
            "action": {"type": "string", "enum": list(a.options)},
            "focus": {"type": "string", "enum": [*focus]},
        },
    }
    prompt = json.dumps(
        {
            "instructions": ins.model_dump(),
            "business_facts": a.metrics,
            "signals": signals,
            "uncertainty": a.uncertainty,
            "urgent": a.urgent,
        },
        sort_keys=True,
    )
    return Request(
        model=provider.settings.identity, prompt=prompt, output_schema=schema
    )


type Boundary = Callable[[Query, UUID, str, Run | None], None]


def execute(
    host: Host,
    task: Query,
    provider: Adapter,
    knowledge: Path | None = None,
    workflow_id: UUID | None = None,
    expected_index: str | None = None,
    boundary: Boundary | None = None,
) -> Run:
    run_id = uuid4()
    extra: tuple[Evidence, ...] = ()
    started = datetime.now(UTC)
    clock = perf_counter()
    ins, digest = load(task.workflow)
    agent = Identity(
        name=task.workflow, version="1.1" if task.workflow == "compliance" else "1.0"
    )
    if boundary:
        boundary(task, run_id, "dispatch", None)
    registry = host.bind(task)
    cfg = provider.settings
    model = cfg.identity
    error = None
    errors = []
    attempts = 0
    output = None
    incoming = outgoing = cost = 0
    provider_ms = None
    stage = "tools"
    try:
        data = {}
        for name in ins.tools:
            if boundary:
                boundary(task, run_id, name, None)
            data[name] = registry.read(name, task.model_dump(mode="json"))
        if len(data["policies"].rows) != 1:
            raise failure("invalid_request")
        stage = "analysis"
        analysis = analyze(task.workflow, data)
        request = request_for(ins, analysis, provider)
        hits = None
        if knowledge is not None:
            stage = "knowledge"
            if boundary:
                boundary(task, run_id, "retrieve", None)
            hits = retrieve(host, task, knowledge, run_id, workflow_id, expected_index)
            extra = tuple(
                Evidence(uri="kb/" + c.chunk, sha256=c.checksum)
                for c in hits.trace.citations
            )
            request = augment(request, hits)
        stage = "provider"
        while True:
            if provider.remaining <= 0:
                raise failure("invalid_request")
            if boundary:
                boundary(task, run_id, "inference", None)
            attempts += 1
            try:
                response = provider.generate(request)
                break
            except ProviderError as exc:
                errors.append(exc.failure.category)
                if (
                    not exc.failure.retryable
                    or attempts > cfg.retries
                    or provider.remaining <= 0
                ):
                    raise
                if cfg.provider != "mock":
                    sleep(0.1 * 2 ** (attempts - 1))
        provider_ms = response.usage.latency_ms
        model = response.model
        incoming = response.usage.input_tokens
        outgoing = response.usage.output_tokens
        cost = response.usage.estimated_micro_usd
        stage = "output"
        Draft202012Validator(request.output_schema).validate(response.output)
        recommendation = Recommendation.model_validate(
            {k: response.output[k] for k in ("action", "focus")}
        )
        kb = answer(hits, response.output, analysis) if hits else None
        uncertain = kb.uncertainty if kb else analysis.uncertainty
        if recommendation.action not in analysis.options:
            raise failure("invalid_output")
        result = Result(
            knowledge=kb,
            task_id=task.task_id,
            workflow=task.workflow,
            agent=agent,
            outcome="conflicting"
            if analysis.conflict or (kb and kb.trace.conflicts)
            else "insufficient"
            if uncertain
            else "confirmed"
            if analysis.findings
            else "clear",
            severity="high"
            if any(f.severity == "high" for f in analysis.findings)
            else "medium"
            if analysis.findings
            else "none",
            findings=analysis.findings,
            evidence=tuple(r.uri for r in (*registry.evidence, *extra)),
            policy="OPS-1",
            recommendation=recommendation,
            escalate=bool(analysis.findings or analysis.urgent or uncertain),
            uncertainty=uncertain,
            metrics=analysis.metrics,
            summary=analysis.summary,
        )
        output = result.model_dump(
            mode="json", exclude={"knowledge"} if kb is None else set()
        )
        stage = "complete"
    except ProviderError as exc:
        error = exc.failure
    except (
        SchemaError,
        ValidationError,
        ValueError,
        KeyError,
        TypeError,
        OverflowError,
    ):
        error = failure(
            "invalid_output" if stage == "output" else "invalid_request"
        ).failure
    except PermissionError:
        # Revocation is permanent for this grant. Preserve a failed run for review.
        error = failure("auth").failure
    except (duckdb.Error, OSError, sqlite3.Error):
        # Classified boundary: no exception payloads (potential credentials) in history.
        error = failure("unavailable").failure
    execution = Execution(
        run_id=run_id,
        task=Task(task_id=task.task_id, instruction=ins.role),
        agent=agent,
        model=model,
        status="failed" if error else "succeeded",
        error=error,
        output=output,
        usage=Usage(
            input_tokens=incoming,
            output_tokens=outgoing,
            estimated_micro_usd=cost,
            latency_ms=int(1000 * (perf_counter() - clock)),
        ),
        tools=tuple(registry.calls),
        evidence=(*registry.evidence, *extra),
    )
    run = Run.model_validate(
        {
            "execution": execution,
            "workflow": task.workflow,
            "instruction_version": ins.version,
            "instruction_sha256": digest,
            "manifest_sha256": host.scope.manifest_sha256,
            "scope_sha256": host.digest,
            "started": started,
            "finished": datetime.now(UTC),
            "mode": "simulated"
            if cfg.provider == "mock"
            else "fixture"
            if provider.fixture
            else "live",
            "cost_basis": "simulated"
            if cfg.provider == "mock"
            else "configured"
            if cfg.input_rate is not None
            else "unknown",
            "attempts": attempts,
            "requested_model": cfg.identity,
            "provider_latency_ms": provider_ms,
            "retries": max(0, attempts - 1),
            "provider_errors": errors,
            "stage": stage,
            "output_sha256": fingerprint(output) if output is not None else None,
        }
    )
    if boundary:
        boundary(task, run_id, "finish", run)
    return run


def save(run: Run, folder: Path) -> Path:
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = folder / f"{run.execution.run_id}.json"
    with path.open("x") as file:
        file.write(run.model_dump_json(indent=2) + "\n")
    return path


def read(folder: Path, run_id: UUID) -> Run:
    run = Run.model_validate_json((folder / f"{run_id}.json").read_bytes())
    if run.execution.run_id != run_id:
        raise ValueError("run identity mismatch")
    return run
