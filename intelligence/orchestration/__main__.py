"""JSON CLI. One workflow UUID addresses one durable LangGraph thread."""

import argparse
import json
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

from intelligence.tools.host import Host

from .contracts import Budget, Decision, Request
from .journal import Journal
from .service import Coordinator
from .supervisor import OBJECTIVES, authorize, build


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--scope", type=Path, default=Path("data/generated/ops4"))
    p.add_argument("--history", type=Path, default=Path("artifacts/workflows"))
    p.add_argument("--knowledge", type=Path)
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("list")
    sub.add_parser("history")
    for name in ("plan", "run", "select"):
        q = sub.add_parser(name)
        q.add_argument("objective", choices=list(OBJECTIVES))
        q.add_argument("--task", type=UUID, action="append", default=[])
        if name == "run":
            q.add_argument("--assisted", action="store_true")
            q.add_argument(
                "--provider", choices=["mock", "ollama", "openai"], default="mock"
            )
            q.add_argument("--live", action="store_true")
            q.add_argument("--model")
            q.add_argument("--input-rate", type=int)
            q.add_argument("--output-rate", type=int)
            q.add_argument("--timeout", type=float, default=15)
            q.add_argument("--threshold", choices=["medium", "high"], default="high")
            q.add_argument(
                "--stop-after", choices=["plan", "schedule", "worker", "collect"]
            )
            for field, definition in Budget.model_fields.items():
                if field != "version":
                    q.add_argument(
                        "--" + field.replace("_", "-"),
                        type=float if field == "seconds" else int,
                        default=definition.default,
                    )
    for name in ("inspect", "events", "review", "resume", "cancel", "export", "child"):
        q = sub.add_parser(name)
        q.add_argument("workflow_id", type=UUID)
        if name == "review":
            q.add_argument("decision", choices=["continue", "reject"])
            q.add_argument("--binding", required=True)
            q.add_argument("--reviewer", required=True)
            q.add_argument("--reason", required=True)
        if name == "export":
            q.add_argument("destination", type=Path)
        if name == "child":
            q.add_argument("task_id", type=UUID)
    args = p.parse_args()
    cmd = args.command
    if cmd == "history":
        print(
            json.dumps(
                sorted(
                    path.parent.name for path in args.history.glob("*/ledger.sqlite")
                )
            )
        )
        return
    if cmd == "list":
        print(json.dumps(OBJECTIVES))
        return
    service = Coordinator(args.scope, args.history, knowledge=args.knowledge)
    if cmd in ("plan", "run", "select"):
        options: dict[str, Any] = {"objective": args.objective, "tasks": args.task}
        if cmd == "run":
            budget = Budget.model_validate(
                {k: vars(args)[k] for k in Budget.model_fields if k != "version"}
            )
            options.update(
                budget=budget,
                threshold=args.threshold,
                assisted=args.assisted,
                provider={
                    "provider": args.provider,
                    "model": args.model,
                    "live": args.live,
                    "timeout": args.timeout,
                    "requests": budget.requests,
                    "input_rate": args.input_rate,
                    "output_rate": args.output_rate,
                    "retries": min(3, budget.retries),
                },
            )
        request = Request.model_validate(options)
        if cmd != "run":
            with closing(Host(args.scope)) as host:
                scope = authorize(host, request)
                print((scope if cmd == "select" else build(scope)).model_dump_json())
                return
        wid = service.create(request)
        result = service.drive(wid, stop_after=args.stop_after)
    else:
        wid = args.workflow_id
        store = Journal(args.history, wid)
        if cmd == "events":
            print(json.dumps(store.events()))
            return
        if cmd == "child":
            print(store.run(args.task_id).model_dump_json())
            return
        if cmd == "cancel":
            stopped = service.cancel(wid)
            print(
                stopped.model_dump_json()
                if stopped
                else json.dumps({"cancellation_requested": True})
            )
            return
        decision = None
        if cmd == "review":
            decision = Decision(
                workflow_id=wid,
                binding=args.binding,
                decision=args.decision,
                reviewer=args.reviewer,
                reason=args.reason,
                timestamp=datetime.now(UTC),
            )
        result = service.drive(
            wid, decision=decision, inspect=cmd in ("inspect", "export")
        )
        if cmd == "export":
            if args.destination.resolve().is_relative_to(args.scope.resolve()):
                p.error("export outside scope")
            with args.destination.open("x") as file:
                file.write(result.result.model_dump_json(indent=2) + "\n")
    print(result.model_dump_json())


if __name__ == "__main__":
    main()
