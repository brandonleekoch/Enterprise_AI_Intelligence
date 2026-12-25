"""Offline controller. Run workers before opening any private labels."""

import json
import os
import subprocess
import sys
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from intelligence.agents.schema import Run
from intelligence.core.domain import Workflow
from intelligence.orchestration.service import Snapshot
from intelligence.orchestration.trial import Trial
from intelligence.providers.operational import Settings
from intelligence.retrieval.search import index_id
from intelligence.synthetic.publish import publish_partition
from intelligence.synthetic.storage import digest
from intelligence.tools.host import Host

from .facts import labels
from .history import History
from .report import metrics
from .score import Card, Rubric
from .verify import evaluate
from .workflow import audit


def launch(
    job: Trial, scope: Path, out: Path, index: Path | None, container: bool
) -> None:
    out.mkdir(mode=0o700)
    env = {k: os.environ[k] for k in ("PATH", "LANG", "HOME") if k in os.environ}
    if job.provider.provider == "openai":
        env["OPENAI_API_KEY"] = os.environ["EAI_WORKER_OPENAI_API_KEY"]
    if container:
        if job.provider.live or os.getuid() == 0:
            raise ValueError("offline non-root only")
        cmd = [
            "docker",
            "run",
            "--rm",
            "-i",
            "--network",
            "none",
            "--read-only",
            "--user",
            str(os.getuid()),
            "--cap-drop",
            "ALL",
            "--security-opt=no-new-privileges",
            "--tmpfs",
            "/tmp:rw,noexec,nosuid,size=64m",
        ]
        for src, target in ((scope, "/scope"), (out, "/out"), (index, "/kb.sqlite")):
            if src:
                if "," in str(src.resolve()):
                    raise ValueError("invalid mount")
                cmd.extend(
                    [
                        "--mount",
                        f"type=bind,source={src.resolve()},target={target}"
                        + ("" if target == "/out" else ",readonly"),
                    ]
                )
        cmd += [
            "--entrypoint",
            ".venv/bin/python",
            "enterprise-ai:coordinator",
            "-B",
            "-m",
            "intelligence.orchestration.trial",
            "/scope",
            "/out",
        ]
        if index:
            cmd.append("/kb.sqlite")
    else:
        cmd = [
            sys.executable,
            "-B",
            "-m",
            "intelligence.orchestration.trial",
            str(scope),
            str(out),
        ]
        if index:
            cmd.append(str(index))
    subprocess.run(
        cmd, input=job.model_dump_json(), text=True, check=True, env=env, timeout=600
    )


def benchmark(
    root: Path,
    folder: Path,
    partition: str,
    rubric: Rubric,
    provider: Settings,
    index: Path | None = None,
    *,
    rounds: int = 1,
    coordinated: bool = False,
    simulate_review: bool = False,
    container: bool = False,
) -> dict[str, Any]:
    if not 1 <= rounds <= 20 or (
        simulate_review and (provider.live or not coordinated)
    ):
        raise ValueError("invalid trial controls")
    key = uuid4()
    work = folder / str(key)
    scope = work / "scope"
    publish_partition(root, scope, partition)
    pinned = index_id(index)
    started = datetime.now(UTC)
    jobs = []
    with closing(Host(scope, partition=partition)) as host:
        roles: tuple[Workflow, ...] = (
            "invoice",
            "support",
            "report",
            "quality",
            "compliance",
            "reconcile",
        )
        eligible = host.task_count()
        for rank in range(1, rounds + 1):
            ids = host.paired_selection(roles, rank)
            if not ids:
                break
            job = Trial(
                partition=partition,
                tasks=ids,
                provider=provider,
                coordinated=coordinated,
                simulate_review=simulate_review,
            )
            out = work / f"output-{rank}"
            launch(job, scope, out, index, container)
            jobs.append((job, out))
        manifest = host.scope.manifest_sha256
        scope_digest = host.digest
    if not jobs:
        raise ValueError("empty cohort")
    if digest(root / "manifest.json") != manifest or index_id(index) != pinned:
        raise ValueError("snapshot changed")
    selected = [tid for job, _ in jobs for tid in job.tasks]
    truth = labels(root, partition, selected)
    store = History(folder)
    cards: list[Card] = []
    workflows = []
    with closing(Host(scope, partition=partition)) as host:
        if host.digest != scope_digest:
            raise ValueError("scope changed")
        for job, out in jobs:
            if coordinated:
                snap = Snapshot.model_validate_json(
                    (out / "snapshot.json").read_bytes()
                )
                if set(job.tasks) != {a.task for a in snap.state.scope.permitted}:
                    raise ValueError("wrong assignments")
                flow, children = audit(snap, out, host, truth, rubric, index)
                workflows.append(store.save(flow))
                cards.extend(store.save(c) for c in children)
            else:
                runs = [
                    Run.model_validate_json(p.read_bytes())
                    for p in sorted(out.glob("*.json"))
                ]
                if sorted(job.tasks) != sorted(r.execution.task.task_id for r in runs):
                    raise ValueError("wrong tasks")
                for r in runs:
                    cards.append(
                        store.save(
                            evaluate(
                                r,
                                host,
                                truth.get(r.execution.task.task_id),
                                rubric,
                                index,
                            )
                        )
                    )
    info = {
        "id": str(key),
        "started": started.isoformat(),
        "dataset": "syn-1",
        "generator": json.loads((root / "manifest.json").read_text())["config"],
        "evaluator": "independent-1",
        "rounds": len(jobs),
        "manifest": manifest,
        "partition": partition,
        "scope": scope_digest,
        "index": pinned,
        "rubric": rubric.model_dump(),
        "eligible": eligible,
        "selected": list(map(str, selected)),
        "configuration": jobs[0][0].model_dump(mode="json", exclude={"tasks"}),
        "container": container,
        "cards": [str(c.evaluation_id) for c in cards],
        "workflows": [str(c.evaluation_id) for c in workflows],
        "metrics": metrics(cards),
        "agents": {
            role: metrics([c for c in cards if c.agent.name == role]) for role in roles
        },
        "workflow_metrics": metrics(workflows) if workflows else None,
        "limitations": "Synthetic OPS-1. No semantic verification. Usage excludes unreported attempts.",
    }
    store.put("benchmark", key, json.dumps(info, sort_keys=True))
    return info
