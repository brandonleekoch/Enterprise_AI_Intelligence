import argparse
import json
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID

from intelligence.agents.schema import Run
from intelligence.orchestration.service import Snapshot
from intelligence.providers.operational import Adapter, Settings
from intelligence.synthetic.publish import publish_partition
from intelligence.tools.host import PARTITIONS, Host

from .benchmark import benchmark
from .facts import labels
from .history import History
from .judge import Opinion, Ratings, adjudicate, judge
from .report import compare, export
from .score import Card, Rubric
from .verify import evaluate
from .workflow import audit


def main() -> None:
    parser = argparse.ArgumentParser(description="Offline synthetic OPS-1 reviewer")
    parser.add_argument("--store", type=Path, default=Path("artifacts/reviewer"))
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("history")
    for name in ("agent", "workflow", "benchmark"):
        p = sub.add_parser(name)
        p.add_argument("root", type=Path)
        p.add_argument("--partition", choices=PARTITIONS, default="development")
        p.add_argument("--independent-validation", action="store_true")
        p.add_argument("--index", type=Path)
        p.add_argument("--rubric", type=Path)
        if name == "benchmark":
            p.add_argument("--rounds", type=int, default=1)
            p.add_argument("--coordinated", action="store_true")
            p.add_argument("--simulate-review", action="store_true")
            p.add_argument("--container", action="store_true")
            p.add_argument(
                "--provider", choices=["mock", "ollama", "openai"], default="mock"
            )
            p.add_argument("--model")
            p.add_argument("--live", action="store_true")
        else:
            p.add_argument("artifact", type=Path)
            if name == "workflow":
                p.add_argument("history", type=Path)
    for name in ("scorecard", "report", "compare", "judge", "adjudicate", "opinion"):
        p = sub.add_parser(name)
        p.add_argument("id", type=UUID)
        if name == "compare":
            p.add_argument("other", type=UUID)
        if name == "judge":
            p.add_argument("artifact", type=Path)
            p.add_argument(
                "--provider", choices=["mock", "ollama", "openai"], default="mock"
            )
            p.add_argument("--model")
            p.add_argument("--live", action="store_true")
        if name == "adjudicate":
            p.add_argument("reviewer")
            p.add_argument("reason")
            p.add_argument("ratings", type=Ratings.model_validate_json)
        if name == "report":
            p.add_argument("--csv", type=Path)
            p.add_argument("--text", action="store_true")
    a = parser.parse_args()
    store = History(a.store)
    if a.command == "history":
        print(json.dumps(store.audit()))
        return
    if a.command == "report":
        info, cards = store.batch(a.id)
        flows = [
            Card.model_validate_json(store.get("card", UUID(w)))
            for w in info["workflows"]
        ]
        if a.csv:
            export(a.csv, cards + flows)
        if a.text:
            print(f"OPS-1 {a.id} / {info['partition']} / {info['eligible']} eligible")
            for c in cards + flows:
                print(
                    c.agent.name,
                    c.task,
                    c.status,
                    c.overall,
                    ", ".join(c.findings + c.critical),
                )
            for key, value in info["metrics"].items():
                print(key, value)
        else:
            print(json.dumps(info, indent=2))
        return
    if a.command == "compare":
        print(
            json.dumps(compare(store.batch(a.id)[1], store.batch(a.other)[1]), indent=2)
        )
        return
    if a.command in ("scorecard", "opinion"):
        print(store.get("card" if a.command == "scorecard" else "opinion", a.id))
        return
    if a.command in ("judge", "adjudicate"):
        o = (
            judge(
                Card.model_validate_json(store.get("card", a.id)),
                Run.model_validate_json(a.artifact.read_bytes()),
                Adapter(
                    Settings(
                        provider=a.provider,
                        model=a.model,
                        live=a.live,
                        requests=1,
                        retries=0,
                    )
                ),
            )
            if a.command == "judge"
            else adjudicate(
                Opinion.model_validate_json(store.get("opinion", a.id)),
                a.reviewer,
                a.reason,
                a.ratings,
            )
        )
        store.opinion(o)
        print(o.model_dump_json())
        return
    if a.partition != "development" and not a.independent_validation:
        parser.error("reserved partition requires explicit independent validation")
    rubric = Rubric.model_validate_json(a.rubric.read_bytes()) if a.rubric else Rubric()
    if a.command == "benchmark":
        settings = Settings(provider=a.provider, model=a.model, live=a.live, retries=0)
        print(
            json.dumps(
                benchmark(
                    a.root,
                    a.store,
                    a.partition,
                    rubric,
                    settings,
                    a.index,
                    rounds=a.rounds,
                    coordinated=a.coordinated,
                    simulate_review=a.simulate_review,
                    container=a.container,
                ),
                indent=2,
            )
        )
        return
    with TemporaryDirectory() as temp:
        scope = Path(temp) / "scope"
        publish_partition(a.root, scope, a.partition)
        with closing(Host(scope, partition=a.partition)) as host:
            if a.command == "agent":
                run = Run.model_validate_json(a.artifact.read_bytes())
                tid = run.execution.task.task_id
                result = evaluate(
                    run,
                    host,
                    labels(a.root, a.partition, [tid]).get(tid),
                    rubric,
                    a.index,
                )
            else:
                snap = Snapshot.model_validate_json(a.artifact.read_bytes())
                truth = labels(
                    a.root, a.partition, [item.task for item in snap.state.progress]
                )
                result, children = audit(snap, a.history, host, truth, rubric, a.index)
                for child in children:
                    store.save(child)
            print(store.save(result).model_dump_json(indent=2))


if __name__ == "__main__":
    main()
