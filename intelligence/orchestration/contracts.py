"""Wire contracts for a development-only review. Stored graph channels use JSON."""

from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, Field, model_validator

from intelligence.agents.schema import Digest, Issue, Strict, Workflow
from intelligence.core.contracts import Count, Evidence, ModelId, Name, Usage
from intelligence.providers.operational import Settings
from intelligence.retrieval.models import Answer

type Objective = Literal["financial", "data", "customer", "enterprise"]
type Status = Literal[
    "pending",
    "planning",
    "running",
    "awaiting_human_review",
    "completed",
    "partially_completed",
    "failed",
    "cancelled",
    "budget_exhausted",
]
type Order = Literal["policy_first", "service_first"]


class Contract(Strict):
    version: Literal["coord-1"] = "coord-1"


class Budget(Contract):
    executions: int = Field(6, ge=1, le=24)
    requests: int = Field(12, ge=1, le=100)
    retries: int = Field(2, ge=0, le=12)
    depth: int = Field(2, ge=1, le=6)
    steps: int = Field(64, ge=1, le=200)
    concurrency: int = Field(2, ge=1, le=6)
    seconds: float = Field(300, gt=0, le=86400)
    tokens: Count = 50000
    micro_usd: Count | None = 0


class Request(Contract):
    objective: Objective
    tasks: tuple[UUID, ...] = Field(default=(), max_length=24)
    budget: Budget = Budget()
    provider: Settings = Settings()
    assisted: bool = False
    threshold: Literal["medium", "high"] = "high"


class Identity(Contract):
    knowledge_index: Digest | None = None
    corpus: Literal["kb-1"] | None = None
    workflow_id: UUID
    scope_digest: Digest
    manifest_digest: Digest
    started: datetime


class Assignment(Contract):
    task: UUID
    agent: Workflow
    case: int = Field(gt=0)
    requires: tuple[UUID, ...] = ()


class Scope(Contract):
    objective: Objective
    permitted: tuple[Assignment, ...]
    missing: tuple[Workflow, ...]


class Plan(Contract):
    order: Order
    assignments: tuple[Assignment, ...]

    @model_validator(mode="after")
    def dag(self) -> Self:
        seen: set[UUID] = set()
        for a in self.assignments:
            if (
                a.task in seen
                or not set(a.requires) <= seen
                or len(set(a.requires)) != len(a.requires)
            ):
                raise ValueError("duplicate, circular or unordered dependency")
            seen.add(a.task)
        return self


class Revision(Contract):
    number: Count
    reason: Literal["additional_analysis", "blocked_dependency"]
    task: UUID


class Handoff(Contract):
    workflow_id: UUID
    execution: UUID
    origin: Workflow
    receiver: Workflow
    source_task: UUID
    target_task: UUID
    case: int
    findings: tuple[Issue, ...]
    evidence: tuple[Evidence, ...]
    reason: Literal["dependency", "additional_analysis"]
    requested: Workflow
    timestamp: AwareDatetime


class Failure(Contract):
    task: UUID | None = None
    category: Name
    retryable: bool = False


class Progress(Contract):
    task: UUID
    case: int
    agent: Workflow
    status: Literal["succeeded", "failed", "blocked", "uncertain", "cancelled"]
    execution: UUID | None = None
    latency_ms: Count | None = None


class Review(Contract):
    workflow_id: UUID
    binding: Digest
    reasons: tuple[Name, ...]
    action: Literal["continue_analysis", "finalize_review", "close_budget"]


class Decision(Contract):
    workflow_id: UUID
    binding: Digest
    decision: Literal["continue", "reject"]
    reviewer: Name = Field(max_length=80)
    reason: Name = Field(max_length=300)
    timestamp: AwareDatetime


class Checkpoint(Contract):
    workflow_id: UUID
    checkpoint_id: Name
    next_nodes: tuple[str, ...]


class Allocation(Contract):
    task: UUID
    retries: Count
    requests: Count
    tokens: Count
    micro_usd: Count | None


class Consumption(Contract):
    executions: Count = 0
    requests: Count = 0
    retries: Count = 0
    tokens: Count = 0
    micro_usd: Count | None = 0
    steps: Count = 0


class Receipt(Contract):
    run_id: UUID | None = None
    model: ModelId
    mode: Literal["simulated", "live", "fixture"]
    attempts: Count
    usage: Usage
    failure: Failure | None = None
    route: Order | None = None


class Frame(Contract):
    identity: Identity
    request: Request
    scope: Scope
    status: Status = "pending"
    plan: Plan | None = None
    revisions: tuple[Revision, ...] = ()
    progress: tuple[Progress, ...] = ()
    handoffs: tuple[Handoff, ...] = ()
    consumed: Consumption = Consumption()
    reserved: tuple[Allocation, ...] = ()
    failures: tuple[Failure, ...] = ()
    review: Review | None = None
    decisions: tuple[Decision, ...] = ()
    unsettled: tuple[Allocation, ...] = ()
    exhausted: Name | None = None
    planner: Receipt | None = None

    @model_validator(mode="after")
    def check_tracking(self) -> Self:
        authorized = {a.task: (a.agent, a.case) for a in self.scope.permitted}
        finished = {p.task for p in self.progress}
        reserved = {r.task for r in self.reserved}
        if (
            len(finished) != len(self.progress)
            or len(reserved) != len(self.reserved)
            or finished & reserved
            or not reserved <= authorized.keys()
        ):
            raise ValueError("overlapping, duplicate or unauthorized work")
        if any(authorized.get(p.task) != (p.agent, p.case) for p in self.progress):
            raise ValueError("wrong task provenance")
        if (self.status == "awaiting_human_review") != (self.review is not None):
            raise ValueError("invalid review state")
        b = self.request.budget
        if (
            len(reserved) > b.concurrency
            or self.consumed.steps > b.steps
            or self.consumed.executions + len(reserved) > b.executions
            or self.consumed.requests + sum(r.requests for r in self.reserved)
            > min(b.requests, self.request.provider.requests)
            or self.consumed.retries + sum(r.retries for r in self.reserved) > b.retries
        ):
            raise ValueError("invalid reservation")
        return self


class Observation(Contract):
    case: int
    issue: Issue
    severity: Literal["medium", "high"]
    sources: tuple[Name, ...]
    executions: tuple[UUID, ...]
    observed: Name
    expected: Name
    delta_cents: int | None
    action: Name


class Brief(Contract):
    knowledge: Answer | None = None
    task: UUID
    case: int
    agent: Workflow
    execution: UUID
    outcome: Name
    summary: Name
    metrics: dict[str, object]
    uncertainty: Name | None


class Summary(Contract):
    briefings: tuple[Brief, ...]
    case_gaps: dict[str, tuple[Workflow, ...]]
    unreported_usage: bool
    identity: Identity
    objective: Objective
    status: Status
    participants: tuple[Workflow, ...]
    tasks: tuple[Progress, ...]
    pending: tuple[UUID, ...]
    findings: tuple[Observation, ...]
    conflicts: tuple[UUID, ...]
    incomplete: tuple[UUID, ...]
    missing: tuple[Workflow, ...]
    recommendations: tuple[Name, ...]
    evidence: dict[str, tuple[Evidence, ...]]
    duration_ms: Count
    consumed: Consumption
    usage: tuple[Receipt, ...]
    cost_basis: Literal["simulated", "configured", "unknown"]
    review: Review | None
    decisions: tuple[Decision, ...]
    failures: tuple[Failure, ...]
    exhausted: Name | None
    narrative: Name
