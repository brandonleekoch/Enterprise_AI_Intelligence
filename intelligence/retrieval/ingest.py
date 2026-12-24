import json
import re
import sqlite3
import subprocess
import sys
import unicodedata
from collections.abc import Iterator
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from intelligence.agents.schema import fingerprint, sha

from .embedding import Encoder, Provider
from .models import (
    DEPT,
    Catalog,
    Chunk,
    Chunking,
    Citation,
    Embedding,
    Event,
    Section,
)


class Article(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str
    body: str


def extract(raw: bytes, fmt: str) -> str:
    if not 0 < len(raw) <= 2_000_000:
        raise ValueError("invalid size")
    if fmt == "pdf":
        try:
            text = subprocess.run(
                [sys.executable, "-I", str(Path(__file__).with_name("pdf.py"))],
                input=raw,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                check=True,
                timeout=6,
            ).stdout.decode()
        except subprocess.SubprocessError:
            raise ValueError("invalid PDF") from None
    elif fmt == "json":
        article = Article.model_validate_json(raw)
        if not article.body.strip():
            raise ValueError("empty body")
        text = f"# {article.title}\n{article.body}"
    elif fmt in ("md", "txt"):
        text = raw.decode("utf-8-sig")
    else:
        raise ValueError("unsupported format")
    text = unicodedata.normalize(
        "NFC", "\n".join(line.rstrip() for line in text.splitlines())
    ).strip()
    if not text or len(text) > 200000 or "\x00" in text or not re.search(r"\w", text):
        raise ValueError("invalid text")
    return text


def split(text: str, cfg: Chunking) -> Iterator[tuple[Section, int, int]]:
    headings = list(re.finditer(r"^(#{1,6}) +(.+)$", text, re.MULTILINE))
    starts = sorted({0, *(h.start() for h in headings)})
    titles = {h.start(): h for h in headings}
    path: dict[int, str] = {}
    for lo, hi in zip(starts, [*starts[1:], len(text)], strict=True):
        if lo in titles:
            match = titles[lo]
            level = len(match[1])
            path = {k: v for k, v in path.items() if k < level}
            path[level] = match[2]
        sec = Section(heading=" / ".join(path.values()) or "body", start=lo, end=hi)
        protected = re.search(
            r"\b(exception|unless|except)\b", text[lo:hi], re.IGNORECASE
        )
        if protected and hi - lo > cfg.size:
            raise ValueError("split long exception into curated sections")
        pos = lo
        while pos < hi:
            end = min(hi, pos + cfg.size)
            if end < hi and cfg.strategy != "fixed":
                patterns = {
                    "sentence": [r"[.!?]\s+"],
                    "paragraph": [r"\n\n+"],
                    "section": [r"\n\n+", r"[.!?]\s+", r"\s+"],
                }
                for pattern in patterns[cfg.strategy]:
                    cuts = [
                        m.end()
                        for m in re.finditer(pattern, text[pos:end])
                        if m.end() > cfg.overlap
                    ]
                    if cuts:
                        end = pos + cuts[-1]
                        break
            if re.search(r"\w", text[pos:end]):
                yield sec, pos, end
            if end == hi:
                break
            pos = end - cfg.overlap


def read_file(path: Path, limit: int) -> bytes:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > limit:
        raise ValueError("invalid source")
    return path.read_bytes()


DEFAULT_CHUNKING = Chunking()
DEFAULT_ENCODER = Provider()


def build(
    folder: Path,
    index: Path,
    cfg: Chunking = DEFAULT_CHUNKING,
    encoder: Encoder = DEFAULT_ENCODER,
    *,
    rebuild: bool = False,
) -> Event:
    catalog = Catalog.model_validate_json(
        read_file(folder / "catalog.json", 24_000_000)
    )
    docs = {d.key: d for d in catalog.documents}
    if len(docs) != len(catalog.documents):
        raise ValueError("duplicate revision")
    config = [cfg.model_dump(), encoder.space.model_dump()]
    now = datetime.now(UTC)
    index.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(index)) as db, db:
        db.executescript("""create table if not exists settings(id text,config text);
        create table if not exists docs(key text primary key,doc text,version integer,start text,finish text,published text,roles text,kind text,digest text,body text);
        create table if not exists chunks(key text,data text,embedding text);
        create index if not exists by_doc on chunks(key);
        create table if not exists revisions(key text primary key,digest text);
        create table if not exists events(data text);""")
        db.execute("begin immediate")
        old = db.execute("select config from settings").fetchone()
        if old and json.loads(old[0]) != config and not rebuild:
            raise ValueError("rebuild required")
        previous = {row[0] for row in db.execute("select key from docs")}
        removed = previous - docs.keys()
        for key in previous if rebuild else removed:
            db.execute("delete from chunks where key=?", (key,))
            db.execute("delete from docs where key=?", (key,))
        updated = 0
        for key, d in sorted(docs.items()):
            r = d.revision
            if r.supersedes:
                prior = docs.get(f"{r.document}.{r.supersedes}")
                if not prior or prior.revision.period.published > r.period.published:
                    raise ValueError("missing or unordered predecessor")
            raw = read_file(folder / f"{key}.{d.format}", 2_000_000)
            if sha(raw) != d.checksum:
                raise ValueError("source mismatch")
            digest = fingerprint(d.model_dump(mode="json"))
            saved = db.execute(
                "select digest from revisions where key=?", (key,)
            ).fetchone()
            if saved and saved[0] != digest:
                raise ValueError("immutable publication")
            if key in previous and not rebuild:
                continue
            updated += 1
            text = extract(raw, d.format)
            content = sha(text.encode())
            p = r.period
            acl = d.metadata.access
            roles = [
                role
                for role in acl.roles
                if acl.classification == "internal"
                and acl.department in ("*", DEPT[role])
            ]
            db.execute("insert or ignore into revisions values(?,?)", (key, digest))
            db.execute(
                "insert into docs values(?,?,?,?,?,?,?,?,?,?)",
                (
                    key,
                    r.document,
                    r.version,
                    str(p.effective),
                    str(p.until) if p.until else None,
                    str(p.published),
                    json.dumps(roles),
                    d.metadata.kind,
                    content,
                    text if roles else "",
                ),
            )
            if not roles:
                continue
            count = 0
            for sec, a, b in split(text, cfg):
                count += 1
                if count > 2048:
                    raise ValueError("too many chunks")
                body = text[a:b]
                checksum = sha(body.encode())
                cite = Citation(
                    revision=r,
                    section=sec,
                    start=a,
                    end=b,
                    content_hash=content,
                    chunk=fingerprint([key, a, b, checksum]),
                    checksum=checksum,
                    ingested=now,
                )
                chunk = Chunk(citation=cite, text=body, metadata=d.metadata)
                vec, tokens = encoder.encode(body)
                emb = Embedding(
                    space=encoder.space,
                    generated=now,
                    checksum=checksum,
                    vector=vec,
                    tokens=tokens,
                )
                db.execute(
                    "insert into chunks values(?,?,?)",
                    (key, chunk.model_dump_json(), emb.model_dump_json()),
                )
            if not count:
                raise ValueError("no chunks")
        identity = fingerprint(
            [
                "kb-1",
                [row[0] for row in db.execute("select digest from docs order by key")],
                [
                    fingerprint(row)
                    for row in db.execute(
                        """select json_extract(data,'$.citation.chunk'),json_extract(embedding,'$.vector') from chunks order by key,rowid"""
                    )
                ],
                config,
                sorted(
                    (k, fingerprint(v.model_dump(mode="json"))) for k, v in docs.items()
                ),
            ]
        )
        db.execute("delete from settings")
        db.execute("insert into settings values(?,?)", (identity, json.dumps(config)))
        event = Event(
            index=identity,
            updated=updated,
            removed=len(removed),
            duplicates=db.execute(
                "select count(*)-count(distinct digest) from docs"
            ).fetchone()[0],
            chunks=db.execute("select count(*) from chunks").fetchone()[0],
            timestamp=now,
        )
        db.execute("insert into events values(?)", (event.model_dump_json(),))
        return event
