"""Narrow trusted adapter for an authenticated principal, never an HTTP request field."""

from datetime import datetime
from uuid import UUID

from intelligence.agents.schema import fingerprint
from intelligence.executive.contracts import Catalog, Cell, Source
from intelligence.observability.monitor import health

from .control import Control, require
from .policy import now, reasons
from .store import Transaction


def projection(t: Transaction, at: datetime) -> tuple[Source, tuple[Cell, ...]]:
    state = t.state
    cfg = t.policy
    digest = fingerprint([state["revision"], t.previous[-1]["state"], at.isoformat()])
    src = Source(
        report=digest,
        benchmarks=(),
        configuration=f"governance policy {cfg.version}",
        version="oversight-1",
        period="current",
        as_of=at,
        assumptions=f"Synthetic identities. Operational health uses {cfg.objectives.window_hours} rolling hours of simulated executions.",
        limitation="Registry state and rolling activity are separate from benchmark samples. Eligibility applies only to local development.",
    )
    out = []

    def emit(
        subject: str,
        metric: str,
        value: str | bool | float | None,
        unit: str = "status",
        n: int | None = None,
    ) -> None:
        out.append(
            Cell(
                tool="governance",
                kind="governance",
                subject=subject,
                metric=metric,
                value=value,
                unit=unit,
                n=n,
                source=digest,
            )
        )

    critical = 0
    for name, a in state["agents"].items():
        blocks = reasons(state, name, cfg)
        emit(name, "lifecycle", a["state"])
        emit(name, "eligible", not blocks and a["state"] in ("approved", "active"))
        emit(name, "deployment_blocks", ", ".join(blocks) or "none")
        critical += int("critical_evaluation" in blocks)
    emit("enterprise", "critically_blocked_agents", critical, "agents")
    emit(
        "enterprise",
        "critical_workflows",
        sum(bool(g.get("critical")) for g in state["graphs"].values()),
        "workflows",
    )
    emit(
        "enterprise",
        "open_incidents",
        sum(
            i["stage"] not in ("resolved", "post_review")
            for i in state["incidents"].values()
        ),
        "incidents",
    )
    emit(
        "enterprise",
        "critical_incidents",
        sum(
            i["severity"] == "critical"
            and i["stage"] not in ("resolved", "post_review")
            for i in state["incidents"].values()
        ),
        "incidents",
    )
    emit(
        "enterprise",
        "policy_denials",
        sum(e["outcome"] == "deny" for e in t.previous),
        "events",
    )
    emit(
        "enterprise",
        "pending_approvals",
        sum(
            q["status"] == "pending"
            and q["configuration"] == state["revision"]
            and datetime.fromisoformat(q["expires"]) > at
            for q in state["requests"].values()
        ),
        "requests",
    )
    h = health(
        [x for x in state["traces"].values() if x["mode"] == "simulated"],
        cfg.objectives,
        at,
    )
    emit("enterprise", "health", h["health"], n=h["sample"])
    emit(
        "enterprise",
        "throughput",
        h["throughput_hour"] if h["sample"] else None,
        "executions/hour",
        h["sample"],
    )
    return src, tuple(out)


class Desk:
    def __init__(self, control: Control, actor: str):
        self._control = control
        self._actor = actor

    def clock(self) -> datetime:
        return now()

    def read(self, key: UUID, provider: str, model: str) -> tuple[str, Catalog]:
        with self._control._tx(self._actor, "brief", str(key)) as t:
            require(t.policy.executive_enabled, "disabled")
            require(
                provider == "mock"
                or f"{provider}/{model}" in t.policy.executive_models,
                "executive_provider",
            )
            pub = t.state.get("executive", {})
            require(
                pub
                and pub["policy"] == t.policy.version
                and pub["pricing"] == t.state["pricing"]
                and fingerprint(pub["catalog"]) == pub["digest"],
                "unapproved_publication",
            )
            catalog = Catalog.model_validate(pub["catalog"])
            src, values = projection(t, now())
            # Only the approved aggregate contract crosses into the executive runtime.
            data = Catalog(
                approved=catalog.approved,
                sources=catalog.sources | {src.report: src},
                rows=catalog.rows | {"governance": values},
            )
            state = t.previous[-1]["state"]
            t.log(
                "executive_query",
                "aggregates",
                "allow",
                provider=provider,
                publication=pub["digest"],
            )
            return state, data

    def finish(
        self,
        key: UUID,
        state: str,
        intent: str,
        tools: tuple[str, ...],
        status: str,
        latency: int,
        tokens: int | None,
        requests: int,
    ) -> None:
        with self._control._tx(self._actor, "brief", str(key)) as t:
            require(
                t.policy.executive_enabled and state == t.previous[-1]["state"],
                "authority_changed",
            )
            for tool in tools:
                t.log(
                    "executive_tool",
                    tool,
                    "attempted" if status == "abstained" else "read",
                )
            t.log(
                "executive_result",
                intent,
                status,
                latency_ms=latency,
                tokens=tokens,
                requests=requests,
            )
