"""One SQLite intent ledger per workflow, independent of LangGraph checkpoint writes."""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

from intelligence.agents.schema import Run, sha

from .contracts import Receipt


class Uncertain(RuntimeError):
    """An intent exists but no durable outcome. Never automatically replay."""


class Journal:
    def __init__(self, folder: Path, workflow_id: UUID):
        self.folder = folder / str(workflow_id)
        self.workflow_id = workflow_id
        self.db = self.folder / "ledger.sqlite"

    @contextmanager
    def lock(self) -> Iterator[None]:
        import fcntl

        with (self.folder / "lock").open("a") as file:
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            yield

    def create(self, initial: str) -> None:
        self.folder.mkdir(parents=True, mode=0o700)
        with closing(sqlite3.connect(self.db)) as db, db:
            db.executescript("""create table effects(key text primary key, body text, digest text);
            create table events(seq integer primary key, at text,kind text,payload text);
            create table initial(frame text, digest text);""")
            db.execute(
                "insert into initial values(?,?)", (initial, sha(initial.encode()))
            )

    def initial(self) -> str:
        with closing(sqlite3.connect(self.db)) as db:
            body, digest = db.execute("select * from initial").fetchone()
        if sha(body.encode()) != digest:
            raise ValueError("invalid initial request")
        return str(body)

    def event(self, kind: str, **data: Any) -> None:
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute(
                "insert into events(at,kind,payload) values(?,?,?)",
                (datetime.now(UTC).isoformat(), kind, json.dumps(data, default=str)),
            )

    def events(self) -> list[dict[str, Any]]:
        with closing(sqlite3.connect(self.db)) as db:
            return [
                dict(
                    workflow_id=str(self.workflow_id),
                    seq=n,
                    at=t,
                    event=k,
                    **json.loads(p),
                )
                for n, t, k, p in db.execute("select * from events order by seq")
            ]

    def has_intent(self, key: str) -> bool:
        with closing(sqlite3.connect(self.db)) as db:
            return (
                db.execute("select 1 from effects where key=?", (key,)).fetchone()
                is not None
            )

    def claim(self, key: str) -> str | None:
        with closing(sqlite3.connect(self.db)) as db, db:
            if db.execute(
                "insert or ignore into effects(key) values(?)", (key,)
            ).rowcount:
                return None
            return self.lookup(key)

    def lookup(self, key: str) -> str:
        with closing(sqlite3.connect(self.db)) as db:
            row = db.execute(
                "select body,digest from effects where key=?", (key,)
            ).fetchone()
        if not row or not row[0]:
            raise Uncertain(key)
        if sha(row[0].encode()) != row[1]:
            raise ValueError("artifact checksum mismatch")
        return str(row[0])

    def finish(self, key: str, result: Run | Receipt) -> None:
        body = result.model_dump_json()
        with closing(sqlite3.connect(self.db)) as db, db:
            if (
                db.execute(
                    "update effects set body=?,digest=? where key=? and body is null",
                    (body, sha(body.encode()), key),
                ).rowcount
                != 1
            ):
                raise ValueError("effect already committed")

    def run(self, task: UUID) -> Run:
        result = Run.model_validate_json(self.lookup(str(task)))
        if result.execution.task.task_id != task:
            raise ValueError("artifact task mismatch")
        return result

    @property
    def cancelled(self) -> bool:
        return (self.folder / "cancel").exists()
