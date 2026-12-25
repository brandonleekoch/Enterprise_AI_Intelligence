"""Local fixture CLI. Actor names are simulations, never credentials."""

import argparse
import json
from pathlib import Path
from uuid import UUID

from pydantic import TypeAdapter

from intelligence.agents.schema import Run, fingerprint
from intelligence.analytics.history import export
from intelligence.analytics.models import Report
from intelligence.core.domain import Workflow
from intelligence.finance.model import Book
from intelligence.orchestration.contracts import Request
from intelligence.tools.host import Query

from .control import Control
from .gateway import Gateway
from .oversight import assess
from .policy import Policy


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "command",
        choices=[
            "init",
            "report",
            "audit",
            "policy",
            "pricing",
            "assess",
            "lifecycle",
            "review",
            "request",
            "graph",
            "dispatch",
            "incident",
            "advance",
            "retention",
        ],
    )
    p.add_argument("--actor", required=True)
    p.add_argument("--folder", type=Path, default=Path("artifacts/governance"))
    p.add_argument("--store", type=Path, default=Path("artifacts/reviewer"))
    p.add_argument("--scope", type=Path)
    p.add_argument("--knowledge", type=Path)
    p.add_argument("--agent")
    p.add_argument("--file", type=Path)
    p.add_argument("--id", type=UUID)
    p.add_argument("--benchmark", action="append", type=UUID)
    p.add_argument("--stage")
    p.add_argument("--choice", choices=["approve", "reject"])
    p.add_argument(
        "--reason",
        choices=[
            "evidence_checked",
            "scope_confirmed",
            "insufficient_evidence",
            "mitigation_verified",
        ],
    )
    p.add_argument("--csv", type=Path)
    a = p.parse_args()
    user = a.actor
    c = Control(a.folder)
    result: Report = {"ok": True}
    match a.command:
        case "init":
            c.initialize(user)
        case "report":
            result = c.report(user)
        case "audit":
            result = {"events": c.audit(user)}
        case "lifecycle":
            result["request"] = c.lifecycle(
                user, TypeAdapter(Workflow).validate_python(a.agent), a.stage
            )
        case "pricing" | "assess":
            book = Book.model_validate_json(a.file.read_bytes())
            if a.command == "pricing":
                c.pricing(user, book)
            else:
                result = assess(c, user, a.store, a.benchmark or [], book)
        case "policy":
            c.policy(user, Policy.model_validate_json(a.file.read_bytes()))
        case "review":
            if not a.choice or not a.reason or not a.id:
                p.error("review requires --id, --choice and --reason")
            c.review(user, a.id, a.choice == "approve", a.reason)
        case "request" | "graph" | "dispatch":
            if not a.scope:
                p.error("provide --scope")
            g = Gateway(a.folder, a.scope, a.knowledge)
            if a.command == "dispatch":
                outcome = g.dispatch(user, a.id)
                if isinstance(outcome, Run):
                    result = {
                        "run": str(outcome.execution.run_id),
                        "status": outcome.execution.status,
                    }
                else:
                    result = {
                        "workflow": str(outcome.state.identity.workflow_id),
                        "status": outcome.state.status,
                    }
            else:
                data = a.file.read_bytes()
                result["request"] = g.request(
                    user,
                    Query.model_validate_json(data)
                    if a.command == "request"
                    else Request.model_validate_json(data),
                )
        case "incident":
            if not a.id:
                p.error("provide evidence UUID")
            result["incident"] = c.incident(user, a.agent, a.stage, a.id)
        case "advance":
            result["request"] = c.advance(user, a.id, a.stage)
        case "retention":
            result["expired"] = c.expire_traces(user)
    if a.csv:
        export({"analysis": fingerprint(result), "result": result}, a.csv)
    print(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    try:
        main()
    except (PermissionError, ValueError, KeyError, TypeError, OSError):
        raise SystemExit("request denied or invalid") from None
