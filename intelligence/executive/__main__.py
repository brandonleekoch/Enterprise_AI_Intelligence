"""Local board fixture only. Identity is never a request parameter."""

import argparse
import json
import sqlite3
from pathlib import Path

from intelligence.governance.control import Control
from intelligence.governance.desk import Desk
from intelligence.providers.operational import Adapter, Settings

from .contracts import Query, Scope
from .reporting import markdown
from .service import Limits, Session


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "operation",
        choices=[
            "ask",
            "summary",
            "profile",
            "compare",
            "risks",
            "financial",
            "brief",
            "chat",
            "sources",
        ],
    )
    parser.add_argument("question", nargs="?", default="")
    parser.add_argument("--folder", type=Path, default=Path("artifacts/governance"))
    parser.add_argument(
        "--type",
        choices=["daily", "weekly", "monthly", "financial", "governance", "agent"],
    )
    for field in Scope.model_fields:
        parser.add_argument("--" + field)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--live", action="store_true")
    parser.add_argument(
        "--provider", choices=["mock", "ollama", "openai"], default="mock"
    )
    parser.add_argument("--model-id")
    parser.add_argument("--turns", type=int, default=4)
    a = parser.parse_args()
    scope = Scope.model_validate({k: getattr(a, k) for k in Scope.model_fields})
    if a.operation == "profile" and not scope.agent:
        parser.error("profile requires --agent")
    if a.operation == "brief" and not a.type:
        parser.error("brief requires --type")
    config = Settings(
        provider=a.provider,
        model=a.model_id,
        live=a.live,
        retries=0,
        timeout=5,
        requests=2 * a.turns,
    )
    desk = Desk(Control(a.folder), "board")
    session = Session(desk, Limits(turns=a.turns), Adapter(config) if a.live else None)
    default = {
        "summary": "executive summary",
        "profile": "agent performance",
        "compare": "compare configurations",
        "risks": "operational risks",
        "financial": "",
        "sources": "executive summary",
    }
    while True:
        if a.operation == "chat":
            try:
                text = input("Question> ")
            except EOFError:
                break
            if text == "/reset":
                session.reset()
                continue
            if text == "/quit":
                break
        else:
            text = a.question or default.get(a.operation, "")
        answer = session.ask(
            Query(
                question=text,
                scope=scope,
                briefing="financial" if a.operation == "financial" else a.type,
            )
        )
        if a.operation == "sources":
            print(
                json.dumps(
                    {
                        r: answer.source(r).model_dump(mode="json")
                        for r in answer.highlights
                    },
                    indent=2,
                )
            )
        elif a.json:
            print(
                json.dumps(
                    answer.model_dump(mode="json")
                    | {"chart": [p.model_dump(mode="json") for p in answer.chart()]},
                    indent=2,
                )
            )
        else:
            print(markdown(answer))
        if a.operation != "chat":
            break


if __name__ == "__main__":
    try:
        main()
    except (PermissionError, ValueError, KeyError, OSError, sqlite3.Error):
        raise SystemExit("Executive request denied or evidence unavailable.") from None
