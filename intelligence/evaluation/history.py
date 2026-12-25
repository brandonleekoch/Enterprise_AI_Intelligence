"""Append-only API over reviewer-owned SQLite. Local storage is not tamper proof."""

import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

from .judge import Opinion
from .score import Card


class History:
    def __init__(self, folder: Path):
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.path = folder / "assessments.sqlite"
        with closing(sqlite3.connect(self.path)) as db:
            db.executescript("""create table if not exists artifacts(id text primary key,kind text,body text);
            create table if not exists audit(seq integer primary key,at text,id text,kind text);""")

    def put(self, kind: str, key: UUID, body: str) -> str:
        with closing(sqlite3.connect(self.path)) as db, db:
            if db.execute(
                "insert or ignore into artifacts values(?,?,?)", (str(key), kind, body)
            ).rowcount:
                db.execute(
                    "insert into audit(at,id,kind) values(?,?,?)",
                    (datetime.now(UTC).isoformat(), str(key), kind),
                )
            row = db.execute(
                "select body from artifacts where id=? and kind=?", (str(key), kind)
            ).fetchone()
            if not row or (kind != "card" and body != row[0]):
                raise ValueError("historical identity collision")
            return str(row[0])

    def get(self, kind: str, key: UUID) -> str:
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute(
                "select body from artifacts where id=? and kind=?", (str(key), kind)
            ).fetchone()
        if not row:
            raise KeyError(key)
        return str(row[0])

    def audit(self) -> list[dict[str, Any]]:
        with closing(sqlite3.connect(self.path)) as db:
            return [
                {"sequence": n, "at": at, "id": key, "kind": kind}
                for n, at, key, kind in db.execute("select * from audit order by seq")
            ]

    def save(self, c: Card) -> Card:
        stored = Card.model_validate_json(
            self.put("card", c.evaluation_id, c.model_dump_json())
        )

        if stored.model_copy(update={"timestamp": c.timestamp}) != c:
            raise ValueError("card identity collision")
        return stored

    def opinion(self, o: Opinion) -> None:
        self.get("card", o.evaluation)
        self.put("opinion", o.id, o.model_dump_json())

    def batch(self, key: UUID) -> tuple[dict[str, Any], list[Card]]:
        info = json.loads(self.get("benchmark", key))
        return info, [
            Card.model_validate_json(self.get("card", UUID(i))) for i in info["cards"]
        ]
