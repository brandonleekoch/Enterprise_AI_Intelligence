import json
import math
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path
from time import perf_counter
from typing import Protocol
from uuid import UUID

from intelligence.agents.schema import fingerprint, sha

from .embedding import Encoder, Provider, words
from .models import DEPT, Chunk, Embedding, Hits, Search, Space, Trace


def connect(index: Path) -> sqlite3.Connection:
    db = sqlite3.connect(index.resolve().as_uri() + "?mode=ro", uri=True)
    db.execute("pragma trusted_schema=off")
    db.execute("begin")
    return db


def index_id(index: Path | None) -> str | None:
    if index is None:
        return None
    with closing(connect(index)) as db:
        return str(db.execute("select id from settings").fetchone()[0])


class Reranker(Protocol):
    def __call__(self, query: str, chunk: Chunk) -> float: ...


def authority(query: str, chunk: Chunk) -> float:
    return 0.004 * chunk.metadata.authority + 0.02 * (
        chunk.citation.revision.document.casefold() in words(query)
    )


def bm25(query: str, rows: list[Chunk]) -> dict[int, float]:
    terms = set(words(query))
    docs = [Counter(words(c.text + " " + c.citation.revision.document)) for c in rows]
    counts = Counter(t for d in docs for t in terms.intersection(d))
    avg = sum(d.total() for d in docs) / max(1, len(docs))
    scores = {}
    for i, d in enumerate(docs):
        score = sum(
            math.log(1 + (len(docs) - counts[t] + 0.5) / (counts[t] + 0.5))
            * d[t]
            * 2.2
            / (d[t] + 1.2 * (0.25 + 0.75 * d.total() / avg))
            for t in sorted(terms.intersection(d))
        )
        if score:
            scores[i] = (
                score
                + 20 * (rows[i].citation.revision.document.casefold() in terms)
                + 4 * (query.casefold() in rows[i].text.casefold())
            )
    return scores


def search(
    index: Path,
    q: Search,
    *,
    encoder: Encoder | None = None,
    expected: str | None = None,
    run: UUID | None = None,
    workflow: UUID | None = None,
    reranker: Reranker = authority,
) -> Hits:
    started = perf_counter()
    f = q.filters
    rows: list[Chunk] = []
    vec: dict[int, float] = {}
    tokens = None
    with closing(connect(index)) as db:
        identity, raw = db.execute("select id,config from settings").fetchone()
        if expected and identity != expected:
            raise ValueError("index changed")
        space = Space.model_validate(json.loads(raw)[1])
        vector: tuple[float, ...] = ()
        if q.mode != "keyword":
            encoder = encoder or Provider()
            if space != encoder.space:
                raise ValueError("embedding space mismatch")
            vector, tokens = encoder.encode(q.query)
        # Resolve supersession before checking ACL. A restricted successor cannot revive a predecessor.
        cursor = db.execute(
            """with visible as (
        select *,row_number() over(partition by doc order by version desc) as priority from docs
        where start<=:at and published<=:cutoff and (:doc is null or doc=:doc))
        select data,embedding,body,digest,doc,version from visible join chunks using(key)
        where priority=1 and (finish is null or finish>:at)
        and exists(select 1 from json_each(roles) where value=:role)
        and (:version is null or version=:version) and (:kind is null or kind=:kind)
        order by key,chunks.rowid""",
            {
                "at": str(f.at),
                "cutoff": str(f.cutoff),
                "role": f.role,
                "doc": f.document,
                "version": f.version,
                "kind": f.kind,
            },
        )
        for data, blob, body, digest, doc, version in cursor:
            c = Chunk.model_validate_json(data)
            ref = c.citation
            acl = c.metadata.access
            period = ref.revision.period
            if (
                f.role not in acl.roles
                or acl.department not in ("*", DEPT[f.role])
                or acl.classification != "internal"
                or period.published > f.cutoff
                or period.effective > f.at
                or (period.until and f.at >= period.until)
            ):
                raise ValueError("invalid retrieval scope")
            if (
                ref.revision.document != doc
                or ref.revision.version != version
                or not 0
                <= ref.section.start
                <= ref.start
                < ref.end
                <= ref.section.end
                <= len(body)
                or body[ref.start : ref.end] != c.text
                or sha(body.encode()) != digest
                or ref.content_hash != digest
                or ref.chunk
                != fingerprint([f"{doc}.{version}", ref.start, ref.end, ref.checksum])
                or sha(c.text.encode()) != ref.checksum
            ):
                raise ValueError("corrupt chunk")
            if vector:
                e = Embedding.model_validate_json(blob)
                if e.space != space or e.checksum != c.citation.checksum:
                    raise ValueError("invalid vector provenance")
                sim = math.sumprod(vector, e.vector)
                if sim > 0:
                    vec[len(rows)] = sim
            rows.append(c)
    lex = bm25(q.query, rows) if q.mode != "vector" else {}
    scores: dict[int, float] = defaultdict(float)
    if q.mode in ("hybrid", "rerank"):
        for ranking in (lex, vec):
            for rank, i in enumerate(sorted(ranking, key=lambda i: -ranking[i]), 1):
                if space.provider != "hash-test" or i in lex:
                    scores[i] += 1 / (60 + rank)
    else:
        scores = lex if q.mode == "keyword" else vec
    if q.mode == "rerank":
        for i in scores:
            scores[i] += reranker(q.query, rows[i])
    order = sorted(scores, key=lambda i: (-scores[i], i))
    # Prefer one passage per document before filling remaining slots.
    seen: set[str] = set()
    first: list[int] = []
    rest: list[int] = []
    for i in order:
        name = rows[i].citation.revision.document
        (rest if name in seen else first).append(i)
        seen.add(name)
    selected: list[Chunk] = []
    used = 0
    hashes: set[str] = set()
    conflicts = set()
    peers: dict[tuple[str, int], dict[str, Chunk]] = defaultdict(dict)
    for c in rows:
        m = c.metadata
        peers[m.topic, m.authority].setdefault(m.position, c)
    for i in first + rest:
        c = rows[i]
        if c.citation.checksum in hashes:
            continue
        m = c.metadata
        group = peers[m.topic, m.authority]
        bundle = list(group.values()) if len(group) > 1 else [c]
        size = sum(len(item.text.encode()) for item in bundle)
        if len(group) > 1:
            conflicts.add(m.topic)
        if used + size > q.context_bytes or len(selected) + len(bundle) > q.k:
            if len(group) > 1:
                break
            continue
        selected.extend(bundle)
        used += size
        hashes.update(item.citation.checksum for item in bundle)
        if len(selected) >= q.k:
            break
    trace = Trace(
        index=identity,
        workflow=workflow,
        run=run,
        mode=q.mode,
        k=q.k,
        limit=q.context_bytes,
        filters=f,
        space=space,
        query_tokens=tokens,
        candidates=len(rows),
        selected_bytes=used,
        elapsed_ms=(perf_counter() - started) * 1000,
        conflicts=tuple(sorted(conflicts)),
        citations=tuple(c.citation for c in selected),
        abstain=not selected or bool(conflicts),
    )
    return Hits(trace=trace, chunks=tuple(selected))
