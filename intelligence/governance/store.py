"""One serialized policy transaction, including denied operations."""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from uuid import UUID, uuid4

from intelligence.agents.schema import fingerprint
from intelligence.analytics.models import Report

from .policy import DIRECTORY, RIGHTS, RISKS, Policy, now, registry, risk


@dataclass
class Transaction:
    actor: str
    correlation: str
    state: Report
    policy: Policy
    events: list[Report] = field(default_factory=list)
    previous: list[Report] = field(default_factory=list)

    def log(self, action: str, resource: str, outcome: str, **detail: object) -> None:
        self.events.append(
            {
                "id": str(uuid4()),
                "at": now().isoformat(),
                "actor": self.actor,
                "action": action,
                "resource": resource,
                "outcome": outcome,
                "correlation": self.correlation,
                "policy": self.policy.version,
                "configuration": self.state["revision"],
                "detail": detail,
            }
        )


def check(db: sqlite3.Connection) -> tuple[Report, str, list[Report]]:
    record = db.execute("select body,head from control where id=1").fetchone()
    if not record:
        raise PermissionError("missing control state")
    state = json.loads(record[0])
    previous = "0" * 64
    events: list[Report] = []
    for seq, body, digest in db.execute(
        "select seq,body,digest from audit order by seq"
    ):
        event = json.loads(body)
        if seq != len(events) + 1 or fingerprint([previous, seq, event]) != digest:
            raise PermissionError("audit integrity")
        previous = digest
        events.append(event)
    if not events or record[1] != previous or events[-1]["state"] != fingerprint(state):
        raise PermissionError("audit integrity")
    return state, previous, events


def append(
    db: sqlite3.Connection,
    state: Report,
    previous: str,
    offset: int,
    events: list[Report],
) -> None:
    snap = fingerprint(state)
    for seq, event in enumerate(events, offset + 1):
        event["state"] = snap
        previous = fingerprint([previous, seq, event])
        db.execute(
            "insert into audit values(?,?,?)", (seq, json.dumps(event), previous)
        )
    db.execute(
        "insert or replace into control values(1,?,?)", (json.dumps(state), previous)
    )


class Store:
    def __init__(self, folder: Path):
        self.folder = folder
        self.path = folder / "governance.sqlite"

    def initialize(self, actor: str) -> None:
        if actor != "root":
            raise PermissionError("platform administrator required")
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.path.touch(mode=0o600, exist_ok=False)
        policy = Policy()
        state: Report = {
            "version": "governance-1",
            "revision": 1,
            "policies": {"1": policy.model_dump(mode="json")},
            "policy": policy.model_dump(mode="json"),
            "agents": registry(),
            "requests": {},
            "incidents": {},
            "traces": {},
            "graphs": {},
            "pricing": None,
            "reports": {},
            "risks": {
                k: risk(k, "enterprise", "threat-model", False, False) for k in RISKS
            },
        }
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executescript(
                "create table audit(seq integer primary key,body text,digest text);create table control(id integer primary key,body text,head text);"
            )
            tx = Transaction(actor, str(uuid4()), state, policy)
            for role in state["agents"]:
                tx.log("register", role, "draft")
            append(db, state, "0" * 64, 0, tx.events)

    def _open(self) -> sqlite3.Connection:
        db = sqlite3.connect(
            self.path.resolve().as_uri() + "?mode=rw", uri=True, timeout=15
        )
        db.execute("pragma trusted_schema=off")
        db.execute("begin immediate")
        return db

    @contextmanager
    def _tx(
        self, actor: str, right: str, correlation: str | None = None
    ) -> Iterator[Transaction]:
        with closing(self._open()) as db:
            state, head, events = check(db)
            policy = Policy.model_validate(state["policy"])
            tx = Transaction(
                actor if actor in DIRECTORY else "unknown",
                str(UUID(correlation)) if correlation else str(uuid4()),
                state,
                policy,
                previous=events,
            )
            try:
                if actor not in DIRECTORY or right not in RIGHTS[DIRECTORY[actor][0]]:
                    raise PermissionError("role_denied")
                yield tx
            except PermissionError as exc:
                original = json.loads(
                    db.execute("select body from control").fetchone()[0]
                )
                tx.state = original
                tx.policy = policy
                tx.events = []
                tx.log(
                    right,
                    "gateway",
                    "deny",
                    reason=exc.args[0]
                    if isinstance(exc, Denied)
                    else "role_or_scope_denied",
                )
                if right in ("execute", "review"):
                    code = tx.events[-1]["detail"]["reason"]
                    original["risks"][tx.events[-1]["id"]] = risk(
                        "unauthorized_access",
                        "enterprise",
                        tx.events[-1]["id"],
                        True,
                        code
                        in (
                            "department",
                            "knowledge_forbidden",
                            "scope",
                            "tool_restricted",
                        ),
                    )
                append(db, original, head, len(events), tx.events)
                db.commit()
                raise
            if not tx.events:
                tx.log(right, "gateway", "allow")
            append(db, state, head, len(events), tx.events)
            db.commit()

    def audit(self, actor: str) -> list[Report]:
        with self._tx(actor, "audit"):
            pass
        with closing(self._open()) as db:
            return check(db)[2]


class Denied(PermissionError):
    """Internal fixed reason codes only."""
