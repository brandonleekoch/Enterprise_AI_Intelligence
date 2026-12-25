from datetime import date, datetime
from decimal import Decimal
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from intelligence.agents.schema import Strict, fingerprint
from intelligence.core.domain import Digest, Workflow
from intelligence.orchestration.contracts import Objective

type Cohort = Literal["baseline", "rag", "coordinated", "stress"]
type Tool = Literal[
    "operations",
    "evaluation",
    "finance",
    "governance",
    "monitor",
    "forecast",
    "comparison",
]
type Intent = Literal[
    "performance",
    "operations",
    "weakness",
    "value",
    "cost",
    "capacity",
    "investment",
    "risk",
    "deployment",
    "trend",
    "compare",
    "scenario",
    "priorities",
    "drivers",
    "clarify",
    "unavailable",
    "denied",
]
type Brief = Literal["daily", "weekly", "monthly", "financial", "governance", "agent"]
type Department = Literal[
    "Procurement",
    "Finance",
    "Data Management",
    "Operations",
    "Customer Support",
    "Compliance",
]
type Kind = Literal[
    "independent evaluation",
    "simulated execution",
    "modeled economics",
    "hypothetical forecast",
    "governance",
    "observational comparison",
    "statistical monitoring",
]


class Scope(Strict):
    cohort: Cohort | None = None
    against: Cohort | None = None
    agent: Workflow | None = None
    workflow: Objective | None = None
    model: str | None = Field(None, pattern=r"^[a-zA-Z0-9._-]{1,64}$")
    department: Department | None = None
    start: date | None = None
    end: date | None = None

    @model_validator(mode="after")
    def valid(self) -> Self:
        if self.start and self.end and self.start > self.end:
            raise ValueError("reversed period")
        return self


class Query(Strict):
    question: str = Field(default="", max_length=512)
    scope: Scope = Scope()
    briefing: Brief | None = None
    reset: bool = False


class Plan(Strict):
    intent: Intent
    scope: Scope
    tools: tuple[Tool, ...] = Field(max_length=7)
    briefing: Brief | None = None


class Source(Strict):
    report: Digest
    benchmarks: tuple[UUID, ...]
    version: str
    configuration: str
    period: str
    as_of: datetime
    assumptions: str
    limitation: str


class Cell(Strict):
    tool: Tool
    source: Digest
    subject: str
    metric: str
    value: int | float | str | bool | None
    unit: str
    n: int | None = Field(None, ge=0)
    kind: Kind

    @property
    def ref(self) -> str:
        return fingerprint(self.model_dump(mode="json"))[:20]


class Catalog(Strict):
    version: Literal["catalog-1"] = "catalog-1"
    approved: datetime
    sources: dict[str, Source]
    rows: dict[str, tuple[Cell, ...]]

    @model_validator(mode="after")
    def valid(self) -> Self:
        if any(v.report != k for k, v in self.sources.items()) or any(
            c.source not in self.sources for batch in self.rows.values() for c in batch
        ):
            raise ValueError("source mismatch")
        return self


class Advice(Strict):
    priority: Literal["critical", "high", "normal"]
    subject: str
    action: str
    risk: str
    owner: str
    benefit: str | None = None
    limitation: str
    evidence: tuple[str, ...] = Field(min_length=1)


class Usage(Strict):
    provider: str
    model: str
    mode: Literal["deterministic", "fixture", "live"]
    requests: int
    tokens: int | None
    tools: int
    latency_ms: int


class Point(Strict):
    label: str
    series: str
    value: Decimal
    unit: str
    evidence: str


class Answer(Strict):
    version: Literal["executive-1"] = "executive-1"
    id: UUID
    status: Literal["answered", "partial", "clarify", "abstained", "denied"]
    plan: Plan
    claims: tuple[Cell, ...]
    highlights: tuple[str, ...] = ()
    sources: dict[str, Source]
    recommendations: tuple[Advice, ...]
    limitations: tuple[str, ...]
    interpretation: (
        Literal["review_controls", "review_costs", "collect_evidence", "review_results"]
        | None
    ) = None
    usage: Usage

    @model_validator(mode="after")
    def cited(self) -> Self:
        refs = {c.ref for c in self.claims}
        if (
            not set(self.highlights) <= refs
            or set(self.sources) != {c.source for c in self.claims}
            or any(k != v.report for k, v in self.sources.items())
            or any(not set(a.evidence) <= refs for a in self.recommendations)
        ):
            raise ValueError("unresolved citation")
        return self

    def chart(self) -> list[Point]:
        return [
            Point(
                label=c.subject,
                series=c.metric,
                value=Decimal(str(c.value)),
                unit=c.unit,
                evidence=c.ref,
            )
            for c in self.claims
            if type(c.value) in (int, float)
            or (
                isinstance(c.value, str)
                and c.unit in ("USD", "ratio", "hours", "months")
            )
        ]

    def source(self, ref: str) -> Source:
        for c in self.claims:
            if c.ref == ref:
                return self.sources[c.source]
        raise KeyError("outside answer")
