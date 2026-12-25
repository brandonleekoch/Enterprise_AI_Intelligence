"""Standalone operational worker. Receives scoped data, never private reviewer files."""

import sys
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from uuid import UUID

from pydantic import Field

from intelligence.agents.runtime import execute, save
from intelligence.agents.schema import Strict
from intelligence.providers.operational import Adapter, Settings
from intelligence.tools.host import Host, Query

from .contracts import Decision, Request
from .service import Coordinator


class Trial(Strict):
    partition: Literal["development", "validation", "held_out", "adversarial"]
    tasks: tuple[UUID, ...] = Field(min_length=1, max_length=24)
    provider: Settings
    coordinated: bool
    simulate_review: bool = False


def worker(job: Trial, scope: Path, out: Path, index: Path | None) -> None:
    if job.coordinated:
        c = Coordinator(scope, out, knowledge=index, partition=job.partition)
        wid = c.create(
            Request(objective="enterprise", tasks=job.tasks, provider=job.provider)
        )
        snap = c.drive(wid)
        for _ in range(12):
            if not job.simulate_review or not snap.state.review:
                break
            snap = c.drive(
                wid,
                decision=Decision(
                    workflow_id=wid,
                    binding=snap.state.review.binding,
                    decision="continue",
                    reviewer="simulated-test-only",
                    reason="continue synthetic read-only benchmark",
                    timestamp=datetime.now(UTC),
                ),
            )
        with (out / "snapshot.json").open("x") as file:
            file.write(snap.model_dump_json())
    else:
        with closing(Host(scope, partition=job.partition)) as host:
            for tid in job.tasks:
                task = Query(task_id=tid, workflow=host.describe_task(tid)[1])
                save(execute(host, task, Adapter(job.provider), index), out)


if __name__ == "__main__":
    worker(
        Trial.model_validate_json(sys.stdin.read()),
        Path(sys.argv[1]),
        Path(sys.argv[2]),
        Path(sys.argv[3]) if len(sys.argv) > 3 else None,
    )
