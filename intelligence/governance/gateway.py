"""Governed development admission and live revocation points for trusted local code."""

from contextlib import closing
from datetime import datetime
from pathlib import Path
from uuid import UUID

from intelligence.agents.runtime import execute, load, save
from intelligence.agents.schema import Run
from intelligence.analytics.models import Report
from intelligence.observability.monitor import trace
from intelligence.orchestration.contracts import Decision, Request
from intelligence.orchestration.service import Coordinator, Snapshot
from intelligence.orchestration.supervisor import authorize
from intelligence.providers.operational import Adapter, Settings
from intelligence.retrieval.search import index_id
from intelligence.tools.host import Host, Query

from .control import Control, require, ticket, valid
from .policy import DIRECTORY, reasons
from .store import Denied, Transaction


def validate(t: Transaction, payload: Report) -> list[str]:
    cfg = t.policy
    q = payload["config"]
    graph = payload["kind"] == "graph"
    settings = q["provider"] if graph else q
    require(
        settings["provider"] in cfg.providers and not settings["live"],
        "unapproved_provider",
    )
    require(
        settings["requests"] <= cfg.requests
        and settings["retries"] <= cfg.retries
        and settings["timeout"] <= cfg.seconds,
        "budget",
    )
    require(
        cfg.scope_allowlist is None or payload["scope"] in cfg.scope_allowlist,
        "data_scope",
    )
    require(
        payload["index"] is None
        or (
            cfg.retrieval
            and (cfg.index_allowlist is None or payload["index"] in cfg.index_allowlist)
        ),
        "knowledge_forbidden",
    )
    why = []
    if graph:
        b = q["budget"]
        require(
            cfg.workflows
            and q["objective"] in cfg.objectives_allowed
            and not q["assisted"],
            "workflow_restricted",
        )
        require(
            b["requests"] <= cfg.requests
            and b["retries"] <= cfg.retries
            and b["tokens"] <= cfg.tokens
            and b["executions"] <= cfg.executions
            and b["seconds"] <= cfg.seconds
            and b["micro_usd"] == 0,
            "workflow_budget",
        )
    else:
        require(cfg.tokens >= 1024 * (settings["retries"] + 1), "token_reservation")
    if settings["requests"] > cfg.soft_requests:
        why.append("budget_exception")
    for role in sorted(set(payload["tasks"].values())):
        a = t.state["agents"][role]
        require(DIRECTORY[t.actor][1] in ("*", a["department"]), "department")
        require(role in cfg.enabled and a["state"] in ("testing", "active"), "disabled")
        if a["state"] == "active":
            require(
                not reasons(t.state, role, cfg)
                and a.get("active_policy") == cfg.version
                and a["assessed_index"] == payload["index"]
                and a["assessed_manifest"] == payload["manifest"]
                and a["assessed_workflow"] == graph,
                "deployment_block",
            )
        ins, digest = load(role)
        require(
            digest == a["instruction"]
            and a["model"] == "ops-sim-v1"
            and a["provider"] == settings["provider"],
            "unapproved_configuration",
        )
        require(
            set(ins.tools) == set(a["tools"])
            and not set(ins.tools).intersection(cfg.blocked_tools),
            "tool_restricted",
        )
        if role in cfg.high:
            why.append("high_risk_" + role)
        if any(
            i["resource"] in ("enterprise", role)
            and i["stage"] not in ("resolved", "post_review")
            for i in t.state["incidents"].values()
        ):
            why.append("incident_review_" + role)
        if a["signals"]:
            why.append("policy_exception_" + role)
    return why


class Gateway(Control):
    def __init__(self, folder: Path, scope: Path, knowledge: Path | None = None):
        super().__init__(folder)
        self.scope = scope
        self.knowledge = knowledge

    def request(
        self, actor: str, task: Query | Request, settings: Settings | None = None
    ) -> str:
        with self._tx(actor, "execute") as t, closing(Host(self.scope)) as host:
            try:
                if isinstance(task, Query):
                    host.bind(task)
                    tasks = {str(task.task_id): task.workflow}
                    cfg = (settings or Settings(requests=2)).model_dump(mode="json")
                else:
                    require(settings is None, "ambiguous_provider")
                    tasks = {
                        str(a.task): a.agent for a in authorize(host, task).permitted
                    }
                    cfg = task.model_dump(mode="json")
            except (ValueError, PermissionError) as exc:
                raise Denied("scope") from exc
            require(tasks, "missing_tasks")
            payload = {
                "kind": "single" if isinstance(task, Query) else "graph",
                "tasks": tasks,
                "scope": host.digest,
                "manifest": host.scope.manifest_sha256,
                "index": index_id(self.knowledge),
                "config": cfg,
            }
            codes = validate(t, payload)
            return ticket(
                t,
                "execution",
                next(iter(tasks.values())) if isinstance(task, Query) else "enterprise",
                payload,
                codes,
            )

    def dispatch(self, actor: str, key: UUID) -> Run | Snapshot:
        with self._tx(actor, "execute", str(key)) as t:
            q = t.state["requests"].get(str(key))
            require(
                q
                and q["requester"] == actor
                and q["status"] in ("approved", "allowed", "rejected"),
                "invalid_grant",
            )
            valid(t, q)
            payload = q["payload"]
            require(
                q["action"] in ("execution", "checkpoint")
                and (q["action"] == "checkpoint" or q["status"] != "rejected"),
                "not_authorized",
            )
            spec = payload if q["action"] == "execution" else payload["original"]
            validate(t, spec)
            require(index_id(self.knowledge) == spec["index"], "index_changed")
            with closing(Host(self.scope)) as host:
                require(host.digest == spec["scope"], "scope_changed")
            grant = q["status"]
            q["status"] = "consumed"
            t.log(
                "dispatch",
                q["resource"],
                "allow",
                binding=q["binding"],
                parent=q["correlation"],
            )
        wid: UUID | None = None

        def gate(task: Query, run_id: UUID, action: str, run: Run | None) -> None:
            with self._tx(actor, "execute", str(key)) as tx:
                if run is not None:
                    row = trace(run, str(wid) if wid else None, str(key))
                    tx.state["traces"][str(run_id)] = row
                    for call in run.execution.tools:
                        tx.log(
                            "tool",
                            task.workflow,
                            call.status,
                            tool=call.tool.name,
                            run=str(run_id),
                        )
                    tx.log(
                        "execution",
                        task.workflow,
                        row["status"],
                        run=str(run_id),
                        workflow=row["workflow"],
                        retrieval=row["retrieval"],
                    )
                    return
                valid(tx, q)
                validate(tx, spec)
                require(
                    spec["tasks"].get(str(task.task_id)) == task.workflow,
                    "task_mismatch",
                )
                require(
                    action
                    in (
                        *tx.state["agents"][task.workflow]["tools"],
                        "dispatch",
                        "retrieve",
                        "inference",
                    ),
                    "tool_restricted",
                )
                require(action != "retrieve" or spec["index"] is not None, "no_index")
                tx.log(
                    "boundary",
                    task.workflow,
                    "allow",
                    operation=action,
                    run=str(run_id),
                    workflow=str(wid) if wid else None,
                )

        if spec["kind"] == "single":
            task_id, role = next(iter(spec["tasks"].items()))
            with closing(Host(self.scope)) as host:
                require(host.digest == spec["scope"], "scope_changed")
                run = execute(
                    host,
                    Query(task_id=UUID(task_id), workflow=role),
                    Adapter(Settings.model_validate(spec["config"])),
                    self.knowledge,
                    expected_index=spec["index"],
                    boundary=gate,
                )
                save(run, self.folder / "runs")
                return run
        coordinator = Coordinator(
            self.scope, self.folder / "graphs", knowledge=self.knowledge, boundary=gate
        )
        decision = None
        if q["action"] == "checkpoint":
            wid = UUID(payload["workflow"])
            decision = Decision(
                workflow_id=wid,
                binding=payload["binding"],
                decision="continue" if grant == "approved" else "reject",
                reviewer=q["reviewer"],
                reason=q["justification"],
                timestamp=datetime.fromisoformat(q["decided"]),
            )
        else:
            wid = coordinator.create(Request.model_validate(spec["config"]))
        initial = coordinator.drive(wid, inspect=True).state
        require(
            initial.identity.scope_digest == spec["scope"]
            and initial.identity.knowledge_index == spec["index"]
            and initial.request.model_dump(mode="json") == spec["config"],
            "checkpoint_context",
        )
        result = coordinator.drive(wid, decision=decision)
        with self._tx(actor, "execute", str(key)) as tx:
            review = result.state.review
            data: Report = {
                "status": result.state.status,
                "duration_ms": result.result.duration_ms,
                "interruptions": len(result.state.decisions) + int(review is not None),
                "request": str(key),
            }
            if review:
                valid(tx, q)
                data["pending"] = ticket(
                    tx,
                    "checkpoint",
                    str(wid),
                    {"workflow": str(wid), "binding": review.binding, "original": spec},
                    [review.action, *review.reasons],
                )
            tx.state["graphs"][str(wid)] = data
            tx.log(
                "workflow",
                str(wid),
                result.state.status,
                interruptions=data["interruptions"],
            )
        return result
