"""Single local writer per workflow. No network or database handles in graph state."""

import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal
from uuid import UUID, uuid4

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command
from langsmith import tracing_context

from intelligence.agents.runtime import Boundary
from intelligence.agents.schema import Strict
from intelligence.providers.operational import Adapter
from intelligence.retrieval.search import index_id
from intelligence.tools.host import Host

from .accounting import price
from .aggregate import summarize
from .contracts import (
    Checkpoint,
    Consumption,
    Decision,
    Frame,
    Identity,
    Request,
    Summary,
)
from .engine import Engine, Factory, accept
from .journal import Journal
from .supervisor import authorize, validate


class Snapshot(Strict):
    state: Frame
    checkpoint: Checkpoint | None
    result: Summary
    interrupted: bool


class Coordinator:
    def __init__(
        self,
        scope: Path,
        history: Path,
        factory: Factory = Adapter,
        knowledge: Path | None = None,
        *,
        partition: str = "development",
        boundary: Boundary | None = None,
    ):
        self.boundary = boundary
        self.partition = partition
        self.knowledge = knowledge
        if history.resolve().is_relative_to(scope.resolve()):
            raise PermissionError("history must be separate")
        self.scope = scope
        self.history = history
        self.factory = factory

    def create(self, request: Request) -> UUID:
        with closing(Host(self.scope, partition=self.partition)) as host:
            identity = Identity(
                knowledge_index=index_id(self.knowledge),
                corpus="kb-1" if self.knowledge else None,
                workflow_id=uuid4(),
                scope_digest=host.digest,
                manifest_digest=host.scope.manifest_sha256,
                started=datetime.now(UTC),
            )
            frame = Frame(
                identity=identity,
                request=request,
                scope=authorize(host, request),
                consumed=Consumption(micro_usd=None if price(request) is None else 0),
            )
        Journal(self.history, identity.workflow_id).create(frame.model_dump_json())
        return identity.workflow_id

    def drive(
        self,
        wid: UUID,
        *,
        decision: Decision | None = None,
        inspect: bool = False,
        stop_after: Literal["plan", "schedule", "worker", "collect"] | None = None,
    ) -> Snapshot:
        store = Journal(self.history, wid)
        with (
            store.lock(),
            tracing_context(enabled=False),
            closing(
                sqlite3.connect(store.folder / "graph.sqlite", check_same_thread=False)
            ) as db,
        ):
            initial = Frame.model_validate_json(store.initial())
            if initial.identity.workflow_id != wid:
                raise ValueError("wrong workflow")
            if not inspect and initial.identity.knowledge_index != index_id(
                self.knowledge
            ):
                raise ValueError("restore pinned knowledge index")
            engine = Engine(
                self.scope,
                store,
                self.factory,
                self.knowledge,
                partition=self.partition,
                boundary=self.boundary,
            )
            graph = engine.compile(SqliteSaver(db))
            config = {
                "configurable": {"thread_id": str(wid)},
                "max_concurrency": initial.request.budget.concurrency,
                "recursion_limit": 512,
            }
            before = graph.get_state(config)
            state = (
                Frame.model_validate_json(before.values["frame"])
                if before.values
                else initial
            )
            if (state.identity, state.scope, state.request) != (
                initial.identity,
                initial.scope,
                initial.request,
            ):
                raise ValueError("checkpoint does not match authorization")
            if state.plan:
                validate(state.scope, state.plan)
            if not before.values and store.events():
                raise ValueError("checkpoint unavailable")
            value: Any = (
                {"frame": initial.model_dump_json(), "done": []}
                if not before.values
                else None
            )
            if decision:
                if not before.interrupts:
                    raise PermissionError("no pending review")
                accept(state, decision)
                value = Command(resume=decision.model_dump(mode="json"))
            if not inspect and (not before.values or before.next):
                if before.interrupts and not decision:
                    return self.snapshot(before, state, store)
                with closing(Host(self.scope, partition=self.partition)) as host:
                    if (
                        host.digest != initial.identity.scope_digest
                        or authorize(host, initial.request) != initial.scope
                    ):
                        raise PermissionError("authorization changed")
                for checkpoint in graph.stream(
                    value,
                    config,
                    stream_mode="checkpoints",
                    durability="sync",
                    interrupt_after=[stop_after] if stop_after else None,
                ):
                    store.event(
                        "checkpoint",
                        checkpoint_id=checkpoint["config"]["configurable"][
                            "checkpoint_id"
                        ],
                        next_nodes=checkpoint["next"],
                    )
                after = graph.get_state(config)
                state = Frame.model_validate_json(after.values["frame"])
                if after.interrupts:
                    store.event(
                        "interrupted",
                        review=state.review.model_dump(mode="json")
                        if state.review
                        else None,
                    )
                result = self.snapshot(after, state, store)
                store.event(
                    "boundary",
                    status=state.status,
                    latency_ms=result.result.duration_ms,
                    remaining=len(result.result.pending),
                )
                return result
            return self.snapshot(before, state, store)

    @staticmethod
    def snapshot(current: Any, s: Frame, store: Journal) -> Snapshot:
        checkpoint = None
        finished = None
        if current.values:
            checkpoint = Checkpoint(
                workflow_id=store.workflow_id,
                checkpoint_id=current.config["configurable"]["checkpoint_id"],
                next_nodes=current.next,
            )
            if not current.next and current.created_at:
                finished = datetime.fromisoformat(current.created_at)
        return Snapshot(
            state=s,
            checkpoint=checkpoint,
            result=summarize(s, store, finished),
            interrupted=bool(current.next),
        )

    def cancel(self, wid: UUID) -> Snapshot | None:
        store = Journal(self.history, wid)
        (store.folder / "cancel").touch()
        try:
            status = self.drive(wid, inspect=True)
            if status.state.review:
                return self.drive(
                    wid,
                    decision=Decision(
                        workflow_id=wid,
                        binding=status.state.review.binding,
                        decision="reject",
                        reviewer="local operator",
                        reason="cancel command",
                        timestamp=datetime.now(UTC),
                    ),
                )
            return self.drive(wid)
        except BlockingIOError:
            return None
