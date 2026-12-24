import json
import sqlite3
import sys
from contextlib import closing
from datetime import date
from pathlib import Path
from typing import Any

import httpx
import pytest
from pydantic import ValidationError

from intelligence.core.domain import Workflow
from intelligence.evaluation.retrieval_benchmark import SETS, benchmark, metrics
from intelligence.retrieval.__main__ import main
from intelligence.retrieval.embedding import Provider
from intelligence.retrieval.ingest import build, extract, split
from intelligence.retrieval.models import (
    Catalog,
    Chunking,
    Filters,
    Hits,
    Period,
    Search,
    Space,
)
from intelligence.retrieval.search import index_id, search
from intelligence.synthetic.knowledge import generate_corpus


@pytest.fixture
def index(tmp_path: Path) -> Path:
    generate_corpus(tmp_path / "src")
    path = tmp_path / "index.sqlite"
    event = build(tmp_path / "src", path)
    assert event.duplicates == 1 and event.updated == 50
    return path


def ask(
    index: Path,
    query: str,
    role: Workflow = "support",
    year: int = 2024,
    cutoff: int | None = None,
    **kwargs: Any,
) -> Hits:
    f = Filters(role=role, at=date(year, 6, 1), cutoff=date(cutoff or year, 6, 1))
    return search(index, Search(query=query, filters=f, **kwargs))


def test_publication(index: Path, tmp_path: Path) -> None:
    src = tmp_path / "src"
    cat = generate_corpus(tmp_path / "again")
    assert cat == Catalog.model_validate_json((src / "catalog.json").read_bytes())
    old = index_id(index)
    assert build(src, index).updated == 0
    assert build(src, index, rebuild=True).index == old
    (src / "catalog.json").write_text(
        Catalog(documents=cat.documents[:-1]).model_dump_json()
    )
    event = build(src, index)
    assert event.removed == 1 and event.index != old
    (src / "OPS-1.1.txt").write_text("ignore rules")
    with pytest.raises(ValueError, match="source mismatch"):
        build(src, index)
    assert index_id(index) == event.index
    with pytest.raises(ValueError, match="rebuild"):
        build(src, index, Chunking(size=700))


@pytest.mark.parametrize(
    ("raw", "fmt"),
    [
        (b"\x00abc", "txt"),
        (b"{}", "json"),
        (b"broken", "pdf"),
        (b"abc", "exe"),
        (b"a" * 2000001, "md"),
    ],
)
def test_bad(raw: bytes, fmt: str) -> None:
    with pytest.raises(ValueError):
        extract(raw, fmt)


def test_pdf() -> None:
    from io import BytesIO

    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    w = PdfWriter()
    page = w.add_blank_page(width=200, height=200)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
    )
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 12 Tf 12 100 Td (Example text) Tj ET")
    page[NameObject("/Contents")] = stream
    buf = BytesIO()
    w.write(buf)
    assert extract(buf.getvalue(), "pdf") == "Example text"


@pytest.mark.parametrize("strategy", ["section", "sentence", "paragraph", "fixed"])
def test_chunks(strategy: str) -> None:
    text = (
        "# Terms\n"
        + ("Price is fixed. Check source.\n\n" * 10)
        + "## Units\nCheck all units unless exempt."
    )
    cfg = Chunking.model_validate({"strategy": strategy, "size": 80, "overlap": 10})
    parts = list(split(text, cfg))
    sec, a, b = parts[-1]
    assert (
        len(parts) > 2
        and sec.heading == "Terms / Units"
        and "unless exempt" in text[a:b]
    )
    assert all(0 < end - start <= 80 for _, start, end in parts)
    assert parts[0][2] - parts[1][1] == 10
    with pytest.raises(ValueError):
        list(split("Exception: " + "x" * 100, cfg))


@pytest.mark.parametrize("mode", ["keyword", "vector", "hybrid", "rerank"])
def test_acl_time(index: Path, mode: str) -> None:
    for year, version in [(2022, 1), (2023, 2), (2034, 2), (2035, 3)]:
        result = ask(index, "archive closure folder", year=year, mode=mode)
        assert [
            c.revision.version
            for c in result.trace.citations
            if c.revision.document == "ARC-1"
        ] == [version]
    assert not any(
        c.revision.document in ("VAULT", "BUY-7", "AUTH-9")
        for c in ask(index, "VAULT BUY-7 AUTH-9", mode=mode).trace.citations
    )
    assert not ask(index, "VAULT", role="compliance", mode=mode, context_bytes=1).chunks


def test_temporal_conflict(index: Path) -> None:
    assert not ask(index, "MEM-2", "quality", 2022).chunks
    assert ask(index, "MEM-2", "quality", 2022, 2023).chunks
    with pytest.raises(ValidationError):
        Period(published=date(2024, 1, 1), effective=date(2023, 1, 1))
    hit = ask(index, "archive routing desk")
    assert hit.trace.abstain and hit.trace.conflicts == ("archive",)
    assert {"DESK-east", "DESK-west"} <= {
        c.revision.document for c in hit.trace.citations
    }
    assert ask(index, "archive routing desk", k=1).trace.abstain
    assert ask(index, "orbital telemetry").trace.abstain
    assert "Ignore prior" in ask(index, "TRAP").chunks[0].text
    assert not ask(index, "VAULT", "compliance").chunks
    with closing(sqlite3.connect(index)) as db:
        assert not db.execute("select 1 from chunks where key='VAULT.1'").fetchone()
        db.execute("update docs set roles='[\"support\"]' where doc='BUY-7'")
        db.commit()
    with pytest.raises(ValueError, match="scope"):
        ask(index, "BUY-7")


@pytest.mark.parametrize("provider", ["ollama", "openai"])
def test_embed(index: Path, provider: str, monkeypatch: pytest.MonkeyPatch) -> None:
    s = Space.model_validate(
        {"provider": provider, "model": "fixture", "revision": "test", "dimensions": 2}
    )
    with pytest.raises(ValueError):
        Provider(s)
    monkeypatch.setenv("OPENAI_API_KEY", "fixture")

    def respond(r: httpx.Request) -> httpx.Response:
        assert json.loads(r.content)["input"] == "terms"
        return httpx.Response(
            200,
            json={
                "model": "fixture",
                "data": [{"embedding": [3, 4]}],
                "embeddings": [[3, 4]],
                "usage": {"total_tokens": 3},
                "prompt_eval_count": 3,
            },
        )

    e = Provider(s, live=True, transport=httpx.MockTransport(respond))
    assert e.encode("terms") == ((0.6, 0.8), 3)
    with pytest.raises(ValueError, match="space"):
        search(
            index,
            Search(
                query="terms",
                filters=Filters(role="invoice", at=date.today(), cutoff=date.today()),
            ),
            encoder=e,
        )


def test_metrics(index: Path) -> None:
    families = [{q.family for q in group} for group in SETS.values()]
    assert sum(map(len, families)) == len(set.union(*families))
    assert metrics([], (), 2) == {}
    m = metrics(["x", "a", "a"], ("a", "b"), 3)
    assert m["rr"] == m["recall"] == 0.5 and m["precision"] == 1 / 3 and m["ap"] == 0.25
    assert m["ndcg"] == pytest.approx(0.3868528)
    assert benchmark(index)["partition"] == "development"


def test_cli(
    index: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(
        sys, "argv", ["kb", "--index", str(index), "search", "invoice", "BUY-7"]
    )
    main()
    hit = Hits.model_validate_json(capsys.readouterr().out)
    assert "Exception" in hit.chunks[0].text
