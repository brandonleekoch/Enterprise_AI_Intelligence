import argparse
from datetime import date
from pathlib import Path

from .embedding import Provider
from .ingest import build
from .models import DEPT, Chunking, Filters, Search, Space
from .search import search


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--folder", type=Path, default=Path("artifacts/corpus"))
    p.add_argument("--index", type=Path, default=Path("artifacts/kb.sqlite"))
    p.add_argument("--space", default="{}", help="Space JSON")
    p.add_argument("--live", action="store_true")
    sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate")
    g.add_argument(
        "--profile", default="smoke", choices=["smoke", "development", "enterprise"]
    )
    b = sub.add_parser("index")
    b.add_argument("--rebuild", action="store_true")
    b.add_argument("--strategy", default="section")
    b.add_argument("--size", type=int, default=640)
    b.add_argument("--overlap", type=int, default=32)
    s = sub.add_parser("search")
    s.add_argument("role", choices=list(DEPT))
    s.add_argument("query")
    s.add_argument("--mode", default="rerank")
    s.add_argument("--at", type=date.fromisoformat, default=date(2024, 1, 1))
    s.add_argument("--cutoff", type=date.fromisoformat)
    s.add_argument("--document")
    s.add_argument("--kind")
    s.add_argument("--version", type=int)
    s.add_argument("--k", type=int, default=5)
    s.add_argument("--context-bytes", type=int, default=1800)
    a = p.parse_args()
    if a.cmd == "generate":
        from intelligence.synthetic.knowledge import generate_corpus

        print(len(generate_corpus(a.folder, a.profile).documents))
        return
    provider = Provider(Space.model_validate_json(a.space), live=a.live)
    if a.cmd == "index":
        print(
            build(
                a.folder,
                a.index,
                Chunking(strategy=a.strategy, size=a.size, overlap=a.overlap),
                provider,
                rebuild=a.rebuild,
            ).model_dump_json()
        )
    else:
        filters = Filters(
            role=a.role,
            at=a.at,
            cutoff=a.cutoff or a.at,
            document=a.document,
            version=a.version,
            kind=a.kind,
        )
        print(
            search(
                a.index,
                Search(
                    filters=filters,
                    query=a.query,
                    mode=a.mode,
                    k=a.k,
                    context_bytes=a.context_bytes,
                ),
                encoder=provider,
            ).model_dump_json()
        )


if __name__ == "__main__":
    main()
