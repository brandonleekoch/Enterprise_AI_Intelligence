"""Read frozen reviewer artifacts without opening the private answer files."""

import json
import sqlite3
from contextlib import closing
from datetime import UTC
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid5

import duckdb

from intelligence.agents.schema import Run, fingerprint, sha
from intelligence.evaluation.score import Card
from intelligence.orchestration.service import Snapshot
from intelligence.retrieval.models import DEPT
from intelligence.tools.host import Scope

from .models import Observation, Report


def readonly(path: Path) -> sqlite3.Connection:
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    db.execute("pragma trusted_schema=off")
    db.execute("begin")
    return db


def artifact(db: sqlite3.Connection, key: UUID, kind: str) -> str:
    row = db.execute(
        "select body from artifacts where id=? and kind=?", (str(key), kind)
    ).fetchone()
    if not row:
        raise ValueError("missing assessment artifact")
    return str(row[0])


def read_card(db: sqlite3.Connection, key: UUID, info: Report) -> Card:
    card = Card.model_validate_json(artifact(db, key, "card"))
    expected = uuid5(
        NAMESPACE_URL,
        fingerprint(
            card.model_dump(mode="json", exclude={"evaluation_id", "timestamp"})
        ),
    )
    if (
        key != card.evaluation_id
        or key != expected
        or card.partition != info["partition"]
        or card.manifest != info["manifest"]
        or card.rubric.model_dump() != info["rubric"]
    ):
        raise ValueError("incompatible or modified assessment")
    return card


def load(
    folder: Path, key: UUID, *, financial: Report | None = None
) -> tuple[Report, list[Observation]]:
    with closing(readonly(folder / "assessments.sqlite")) as db:
        info = json.loads(artifact(db, key, "benchmark"))
        if (
            info["id"] != str(key)
            or info["partition"] != "development"
            or info["dataset"] != "syn-1"
        ):
            raise ValueError("development benchmarks only")
        cards = [
            read_card(db, UUID(k), info) for k in info["cards"] + info["workflows"]
        ]
    if len({c.evaluation_id for c in cards}) != len(cards):
        raise ValueError("duplicate assessment")
    base = folder / str(key)
    scope = base / "scope"
    raw = (scope / "scope.json").read_bytes()
    receipt = Scope.model_validate_json(raw)
    if sha(raw) != info["scope"] or receipt.manifest_sha256 != info["manifest"]:
        raise ValueError("scope mismatch")
    with duckdb.connect(
        config={
            "threads": 1,
            "autoload_known_extensions": False,
            "autoinstall_known_extensions": False,
        }
    ) as conn:
        for table in ("tasks", "history", "corrections"):
            path = scope / (table + ".parquet")
            if path.is_symlink() or sha(path.read_bytes()) != receipt.files[table]:
                raise ValueError("source changed")
            conn.execute(
                f"create table {table} as select * from read_parquet(?)", [str(path)]
            )
        conn.execute("set enable_external_access=false")
        details = {
            str(t): (
                str(f),
                role,
                requested.replace(tzinfo=UTC),
                complexity,
                minutes,
                handling,
                rate,
            )
            for t, f, role, requested, complexity, minutes, handling, rate in conn.execute(
                """select task_id,f,workflow,requested_at,complexity,coalesce(fix_minutes,0),handling_minutes,rate_cents
        from tasks join history using(f,history_id) left join corrections using(f,history_id)
        where task_id in (select unnest(?::uuid[]))""",
                [info["selected"]],
            ).fetchall()
        }
    if set(details) != set(info["selected"]):
        raise ValueError("missing selected task metadata")
    info["selected_roles"] = {t: d[1] for t, d in details.items()}
    runs = {}
    graphs = {}
    for directory in sorted(base.glob("output-*")):
        if info["configuration"]["coordinated"]:
            snap = Snapshot.model_validate_json(
                (directory / "snapshot.json").read_bytes()
            )
            wid = snap.state.identity.workflow_id
            graphs[wid] = snap
            with closing(readonly(directory / str(wid) / "ledger.sqlite")) as journal:
                for (text,) in journal.execute(
                    "select body from effects where body is not null and key!='planner'"
                ):
                    run = Run.model_validate_json(text)
                    runs[run.execution.run_id] = run
        else:
            for file in directory.glob("*.json"):
                run = Run.model_validate_json(file.read_bytes())
                runs[run.execution.run_id] = run
    expected_ids = {c.subject for c in cards if c.workflow != c.subject}
    if (
        expected_ids != runs.keys()
        or {c.subject for c in cards if c.subject == c.workflow} != graphs.keys()
    ):
        raise ValueError("benchmark membership mismatch")
    rows = []
    for c in cards:
        role = c.agent.name
        parent = c.subject == c.workflow
        if parent:
            snap = graphs[c.subject]
            tasks = sorted(str(a.task) for a in snap.state.scope.permitted)
            if (
                not tasks
                or not set(tasks) <= details.keys()
                or fingerprint(snap.model_dump(mode="json")) != c.artifact_digest
            ):
                raise ValueError("wrong workflow")
            event = snap.state.identity.started
            task = fingerprint([role, tasks])
            config = fingerprint(
                snap.state.request.model_dump(mode="json", exclude={"tasks"})
            )
        else:
            run = runs[c.subject]
            event = run.started
            tasks = [str(c.task)]
            task = str(c.task)
            if (
                run.scope_sha256 != info["scope"]
                or run.manifest_sha256 != info["manifest"]
                or run.mode != c.mode
                or run.execution.model != c.model
                or run.workflow != role
                or run.execution.task.task_id != c.task
                or details[task][1] != role
                or fingerprint(run.model_dump(mode="json")) != c.artifact_digest
            ):
                raise ValueError("wrong run")
            config = c.configuration
            if c.workflow and (
                c.workflow not in graphs
                or not any(
                    p.execution == c.subject and p.task == c.task
                    for p in graphs[c.workflow].state.progress
                )
            ):
                raise ValueError("wrong workflow attribution")
        if financial is not None:
            financial[str(c.evaluation_id)] = {
                "card": c,
                "execution_record": None if parent else run,
                "tasks": tasks,
                "manual": None if parent else details[task][5],
                "rate_cents": None if parent else details[task][6],
                "usage": None if parent else run.execution.usage,
                "escalated": False
                if parent
                else bool((run.execution.output or {}).get("escalate")),
            }
        values = {
            k: c.checks.get(k)
            for k in ("accuracy", "completed", "compliance", "escalation")
        }
        values.update(
            failure=c.checks.get("execution_failed"),
            abstention=c.checks.get("abstained"),
            critical=bool(c.critical),
        )
        rows.append(
            Observation(
                id=str(c.evaluation_id),
                batch=str(key),
                task=task,
                cases=tuple(sorted({details[t][0] for t in tasks})),
                workflow=str(c.workflow) if c.workflow else None,
                level="workflow" if parent else "agent",
                role=role,
                department="Cross-functional"
                if parent
                else {str(k): v for k, v in DEPT.items()}[role],
                complexity=max(details[t][3] for t in tasks),
                risk="financial control"
                if role in {"invoice", "reconcile", "compliance"}
                else "cross-functional"
                if parent
                else "service and data",
                model=c.model.model,
                provider=c.model.provider,
                version=c.agent.version,
                configuration=config,
                instruction=c.instruction,
                index=c.index,
                population=c.manifest,
                rubric=fingerprint(c.rubric.model_dump()),
                partition=c.partition,
                mode=c.mode,
                event=event,
                processed=c.timestamp,
                requested=None if parent else details[task][2],
                status=c.status,
                values={
                    **values,
                    "evidence": c.dimensions.get("grounding"),
                    "score": c.overall,
                    "latency": c.latency_ms,
                },
                counts=c.counts,
                gates=c.critical,
                reasons=c.findings,
                rework=sum(details[t][4] for t in tasks),
            )
        )
    return info, sorted(rows, key=lambda r: (r.level, r.task, r.id))
