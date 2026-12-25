from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID, uuid4

from intelligence.agents.schema import fingerprint
from intelligence.analytics.models import Report
from intelligence.core.domain import Workflow
from intelligence.finance.model import Book
from intelligence.observability.monitor import health

from .policy import DIRECTORY, RISKS, Policy, now, reasons, risk
from .store import Denied, Store, Transaction


def require(condition: object, reason: str) -> None:
    if not condition:
        raise Denied(reason)


def move(t: Transaction, role: str, target: str) -> None:
    agent = t.state["agents"][role]
    agent["history"].append(
        {
            "from": agent["state"],
            "to": target,
            "actor": t.actor,
            "at": now().isoformat(),
            "request": t.correlation,
        }
    )
    agent["state"] = target
    t.state["revision"] += 1
    t.log("lifecycle", role, target)


def ticket(
    t: Transaction, kind: str, resource: str, payload: Report, why: list[str]
) -> str:
    key = str(uuid4())
    t.state["requests"][key] = {
        "id": key,
        "requester": t.actor,
        "action": kind,
        "resource": resource,
        "risk": "high" if why else "standard",
        "evidence": why,
        "binding": fingerprint(payload),
        "payload": payload,
        "configuration": t.state["revision"],
        "policy": t.policy.version,
        "created": now().isoformat(),
        "expires": (now() + timedelta(minutes=t.policy.ttl_minutes)).isoformat(),
        "status": "pending" if why else "allowed",
        "correlation": t.correlation,
    }
    t.log(
        kind,
        resource,
        "require_review" if why else "allow",
        request=key,
        codes=why or ["in_policy"],
        binding=fingerprint(payload),
    )
    return key


def valid(t: Transaction, q: Report) -> None:
    require(
        q["policy"] == t.policy.version
        and q["configuration"] == t.state["revision"]
        and q["binding"] == fingerprint(q["payload"])
        and now() < datetime.fromisoformat(q["expires"]),
        "stale",
    )


def incident_step(t: Transaction, i: Report, stage: str) -> None:
    i["stage"] = stage
    i["history"].append(
        {
            "stage": stage,
            "actor": t.actor,
            "time": now().isoformat(),
            "request": t.correlation,
        }
    )
    t.state["revision"] += 1
    t.log("incident", i["resource"], stage, id=i["id"], severity=i["severity"])
    t.state["risks"][i["id"]] = i


class Control(Store):
    def policy(self, actor: str, policy: Policy) -> None:
        with self._tx(actor, "policy") as t:
            require(policy.version == t.policy.version + 1, "policy_sequence")
            t.state["policy"] = policy.model_dump(mode="json")
            t.state["policies"][str(policy.version)] = t.state["policy"]
            t.state["revision"] += 1
            t.log(
                "policy",
                "enterprise",
                "changed",
                version=policy.version,
                digest=fingerprint(t.state["policy"]),
            )

    def pricing(self, actor: str, book: Book) -> None:
        with self._tx(actor, "pricing") as t:
            digest = fingerprint(book.model_dump(mode="json"))
            t.state["pricing"] = digest
            t.state["revision"] += 1
            t.log("pricing", "finance", "changed", digest=digest)

    def model(self, actor: str, role: Workflow, model: str) -> None:
        with self._tx(actor, "model") as t:
            a = t.state["agents"][role]
            require(
                a["state"] in ("draft", "testing", "suspended")
                and model in ("disabled", "ops-sim-v1"),
                "unapproved_model",
            )
            a["model"] = model
            t.state["revision"] += 1
            t.log("model", role, "changed", model=model)

    def lifecycle(self, actor: str, role: Workflow, target: str) -> str | None:
        right = {"testing": "testing", "pending": "submit", "suspended": "suspend"}.get(
            target, "lifecycle"
        )
        with self._tx(actor, right) as t:
            a = t.state["agents"][role]
            old = a["state"]
            transitions = {
                "draft": {"testing", "retired"},
                "testing": {"pending", "suspended", "retired"},
                "pending": {"suspended", "retired"},
                "approved": {"active", "suspended", "retired"},
                "active": {"suspended"},
                "suspended": {"reactivate", "retired"},
            }
            require(target in transitions.get(old, set()), "transition")
            if target == "reactivate":
                return ticket(
                    t, "reactivate", role, {"agent": fingerprint(a)}, ["suspension"]
                )
            if target == "active":
                require(
                    not reasons(t.state, role, t.policy)
                    and a.get("approval_revision") == t.state["revision"]
                    and now() < datetime.fromisoformat(a["approval_expires"]),
                    "ineligible",
                )
            move(t, role, target)
            if target == "active":
                a["active_policy"] = t.policy.version
            if target == "pending":
                return ticket(
                    t, "deploy", role, {"agent": fingerprint(a)}, ["deployment"]
                )
            return None

    def review(
        self,
        actor: str,
        key: UUID,
        approve: bool,
        justification: Literal[
            "evidence_checked",
            "insufficient_evidence",
            "mitigation_verified",
            "scope_confirmed",
        ],
    ) -> None:
        with self._tx(actor, "review", str(key)) as t:
            q = t.state["requests"].get(str(key))
            require(
                q and q["status"] == "pending" and actor != q["requester"],
                "self_or_replayed",
            )
            require(
                type(approve) is bool
                and justification
                in (
                    "evidence_checked",
                    "insufficient_evidence",
                    "mitigation_verified",
                    "scope_confirmed",
                ),
                "invalid_reason",
            )
            valid(t, q)
            role = q["resource"]
            action = q["action"]
            q.update(
                status="approved" if approve else "rejected",
                reviewer=actor,
                justification=justification,
                decided=now().isoformat(),
            )
            if action in ("deploy", "reactivate"):
                if approve:
                    if action == "deploy":
                        require(not reasons(t.state, role, t.policy), "ineligible")
                        move(t, role, "approved")
                        t.state["agents"][role].update(
                            approval_revision=t.state["revision"],
                            approval_expires=q["expires"],
                        )
                    else:
                        move(t, role, "testing")
                    q["status"] = "consumed"
                elif action == "deploy":
                    move(t, role, "testing")
            if action == "resolve" and approve:
                incident_step(t, t.state["incidents"][role], "resolved")
                q["status"] = "consumed"
            t.log(
                "review",
                role,
                "approved" if approve else "rejected",
                justification=justification,
                action_type=action,
            )

    def incident(self, actor: str, resource: str, kind: str, evidence: UUID) -> str:
        with self._tx(actor, "incident") as t:
            require(
                isinstance(evidence, UUID)
                and kind in RISKS
                and (resource == "enterprise" or resource in t.state["agents"]),
                "incident_scope",
            )
            key = str(uuid4())
            i = risk(
                kind,
                resource,
                str(evidence),
                True,
                resource in t.policy.high
                or kind in ("compliance", "leakage", "unauthorized_access"),
            )
            i["id"] = key
            t.state["incidents"][key] = i
            incident_step(t, i, "open")
            return key

    def advance(
        self, actor: str, key: UUID, stage: str, owner: str = "steward"
    ) -> str | None:
        with self._tx(actor, "incident", str(key)) as t:
            i = t.state["incidents"][str(key)]
            allowed = {
                "open": ["assigned"],
                "assigned": ["investigating"],
                "investigating": ["escalated", "mitigated"],
                "escalated": ["mitigated"],
                "mitigated": ["resolve"],
                "resolved": ["post_review"],
            }
            require(stage in allowed.get(i["stage"], []), "incident_transition")
            if stage == "assigned":
                require(owner in DIRECTORY, "unknown_owner")
                i["owner"] = owner
            if stage == "resolve":
                return ticket(
                    t, "resolve", str(key), {"evidence": fingerprint(i)}, ["mitigation"]
                )
            incident_step(t, i, stage)
            return None

    def expire_traces(self, actor: str) -> int:
        with self._tx(actor, "retention") as t:
            cutoff = now() - timedelta(days=t.policy.retain_days)
            expired = [
                k
                for k, v in t.state["traces"].items()
                if datetime.fromisoformat(v["at"]) < cutoff
            ]
            for k in expired:
                del t.state["traces"][k]
            t.log("retention", "traces", "expired", count=len(expired))
            return len(expired)

    def report(self, actor: str) -> Report:
        right = {
            "board": "summary",
            "root": "inventory",
            "checker": "inventory",
            "alternate": "inventory",
            "builder": "inventory",
            "qa": "inventory",
        }.get(actor, "report")
        with self._tx(actor, right) as t:
            s = t.state
            agents: Report = {}
            for name, a in s["agents"].items():
                blocks = reasons(s, name, t.policy)
                agents[name] = {
                    **{k: v for k, v in a.items() if k != "assessments"},
                    "risk": "high" if name in t.policy.high else "standard",
                    "blocks": blocks,
                    "deployment_eligible": not blocks
                    and a["state"] in ("approved", "active"),
                    "available": a["state"] in ("testing", "active")
                    and name in t.policy.enabled
                    and "restricted" not in blocks
                    and (a["state"] == "testing" or not blocks),
                }
            result: Report = {
                "version": "oversight-1",
                "policy": s["policy"],
                "audit_integrity": "verified",
                "inventory": agents,
                "revision": s["revision"],
                "readiness": {
                    "control_store": True,
                    "available_agents": sum(a["available"] for a in agents.values()),
                },
            }
            if right == "inventory":
                if actor in ("checker", "alternate"):
                    result["pending"] = {
                        k: v
                        for k, v in s["requests"].items()
                        if v["status"] == "pending"
                        and v["configuration"] == s["revision"]
                        and datetime.fromisoformat(v["expires"]) > now()
                    }
                return result
            result["health"] = {
                k: health(
                    [x for x in s["traces"].values() if x["mode"] == k],
                    t.policy.objectives,
                    now(),
                )
                for k in ("simulated", "live", "fixture")
            }
            cutoff = now() - timedelta(hours=t.policy.objectives.window_hours)
            recent = [
                i
                for i in s["incidents"].values()
                if datetime.fromisoformat(i["history"][0]["time"]) >= cutoff
            ]
            critical_count = sum(i["severity"] == "critical" for i in recent)
            result["incident_sli"] = {
                "incidents": len(recent),
                "critical": critical_count,
                "critical_fraction": critical_count / len(recent) if recent else None,
                "target_max": t.policy.objectives.critical,
                "status": "degraded"
                if recent
                and critical_count / len(recent) > t.policy.objectives.critical
                else "insufficient_data"
                if len(recent) < t.policy.objectives.minimum
                else "healthy",
                "budget_remaining": len(recent) * t.policy.objectives.critical
                - critical_count,
            }
            result["open_incidents"] = sum(
                i["stage"] not in ("resolved", "post_review")
                for i in s["incidents"].values()
            )
            if right == "summary":
                return {
                    k: result[k]
                    for k in ("version", "health", "open_incidents", "incident_sli")
                }
            result["denials"] = [e for e in t.previous if e["outcome"] == "deny"]
            result["agent_health"] = {
                name: health(
                    [
                        v
                        for v in s["traces"].values()
                        if v["agent"] == name and v["mode"] == "simulated"
                    ],
                    t.policy.objectives,
                    now(),
                )
                for name in agents
            }
            result["violations"] = [
                k
                for k, v in s["risks"].items()
                if v["kind"] == "unauthorized_access" and v["basis"] != "hypothetical"
            ]
            result["pending"] = [
                k
                for k, v in s["requests"].items()
                if v["status"] == "pending"
                and v["configuration"] == s["revision"]
                and datetime.fromisoformat(v["expires"]) > now()
            ]
            result["workflow_interruptions"] = sum(
                v["interruptions"] or 0 for v in s["graphs"].values()
            )
            result.update(
                policies=s["policies"],
                risks=s["risks"],
                incidents=s["incidents"],
                approvals=s["requests"],
                graphs=s["graphs"],
                traces=s["traces"],
                assessments=s["reports"],
                pricing=s["pricing"],
            )
            return result
