import argparse
import json
from contextlib import closing
from pathlib import Path
from typing import get_args
from uuid import UUID

from intelligence.agents.runtime import execute, load, read, save
from intelligence.agents.schema import Workflow
from intelligence.providers.operational import Adapter, Settings
from intelligence.tools.host import ACCESS, Host, Query


def main() -> None:
    parser = argparse.ArgumentParser(description="Single-agent OPS-1 development runs")
    parser.add_argument("--history", type=Path, default=Path("artifacts/runs"))
    parser.add_argument("--knowledge", type=Path)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list")
    inspect = sub.add_parser("inspect")
    inspect.add_argument("run_id", type=UUID)
    inspect.add_argument("--export", type=Path)
    for cmd in ("tasks", "run", "batch"):
        p = sub.add_parser(cmd)
        p.add_argument("scope", type=Path)
        p.add_argument("agent", choices=list(ACCESS))
        if cmd == "run":
            p.add_argument("task_id", type=UUID)
        else:
            p.add_argument("--limit", type=int, default=5)
        if cmd != "tasks":
            p.add_argument(
                "--provider", choices=["mock", "ollama", "openai"], default="mock"
            )
            p.add_argument("--model")
            p.add_argument("--emit-records", action="store_true")
            p.add_argument("--live", action="store_true")
            p.add_argument("--timeout", type=float, default=15)
            p.add_argument("--retries", type=int, default=1)
            p.add_argument("--requests", type=int, default=12)
            p.add_argument("--input-rate", type=int)
            p.add_argument("--output-rate", type=int)
    args = parser.parse_args()
    if args.command == "list":
        for workflow in get_args(Workflow.__value__):
            print(workflow, load(workflow)[0].role)
        return
    if args.command == "inspect":
        run = read(args.history, args.run_id)
        if args.export:
            with args.export.open("x") as file:
                file.write(run.model_dump_json(indent=2) + "\n")
        else:
            print(run.model_dump_json(indent=2))
        return
    if args.history.resolve().is_relative_to(args.scope.resolve()):
        parser.error("use a separate history directory")
    with closing(Host(args.scope)) as host:
        tasks = (
            [Query(task_id=args.task_id, workflow=args.agent)]
            if args.command == "run"
            else host.tasks(args.agent, args.limit)
        )
        if args.command == "tasks":
            for task in tasks:
                print(task.task_id)
            return
        provider = Adapter(
            Settings.model_validate({k: vars(args)[k] for k in Settings.model_fields})
        )
        failed = False
        for task in tasks:
            if provider.remaining <= 0:
                parser.error("request budget exhausted")
            run = execute(host, task, provider, args.knowledge)
            save(run, args.history)
            e = run.execution
            failed |= e.status == "failed"
            if args.emit_records:
                print(run.model_dump_json())
                continue
            print(
                json.dumps(
                    {
                        "run": str(e.run_id),
                        "task": str(task.task_id),
                        "mode": run.mode,
                        "status": e.status,
                        "outcome": (e.output or {}).get("outcome"),
                    }
                )
            )
        if failed:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
