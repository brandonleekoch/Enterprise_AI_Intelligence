from datetime import datetime
from typing import Any, Literal, Self

from pydantic import Field, model_validator

from intelligence.agents.schema import fingerprint
from intelligence.core.contracts import Contract

type Report = dict[str, Any]
BINARY = (
    "accuracy",
    "critical",
    "compliance",
    "evidence",
    "failure",
    "abstention",
    "escalation",
    "completed",
)
METRICS = (*BINARY, "score", "latency")


class Policy(Contract):
    version: Literal["monitor-1"] = "monitor-1"
    confidence: float = Field(default=0.95, ge=0.8, le=0.999)
    minimum: int = Field(default=12, ge=5)
    draws: int = Field(default=1999, ge=199, le=20000)
    seed: int = Field(default=42, ge=0)
    rate_change: float = Field(default=0.05, gt=0, le=1)
    score_change: float = Field(default=5, gt=0)
    latency_change: float = Field(default=50, gt=0)
    mix_change: float = Field(default=0.2, gt=0, le=1)
    baseline: int = Field(default=7, ge=3, le=365)
    window: int = Field(default=2, ge=1, le=90)
    persistence: int = Field(default=2, ge=1, le=30)
    cooldown: int = Field(default=5, ge=0)
    alpha: float = Field(default=0.3, gt=0, le=1)
    sigma: float = Field(default=3, ge=2)
    mad: float = Field(default=3.5, ge=1)
    iqr: float = Field(default=1.5, gt=0)
    period: Literal["day", "week", "month"] = "day"
    clock: Literal["event", "processed"] = "event"

    def threshold(self, metric: str) -> float:
        return {
            "spread": self.score_change,
            "score": self.score_change,
            "latency": self.latency_change,
            "mix": self.mix_change,
        }.get(metric, self.rate_change)


class Observation(Contract):
    id: str
    batch: str
    task: str
    cases: tuple[str, ...] = Field(min_length=1)
    workflow: str | None = None
    level: Literal["agent", "workflow"] = "agent"
    role: str
    department: str
    complexity: int | None
    risk: str
    model: str
    provider: str
    version: str
    configuration: str
    instruction: str
    index: str | None = None
    population: str
    rubric: str
    partition: str
    mode: str
    event: datetime
    processed: datetime
    requested: datetime | None = None
    status: str
    values: dict[str, float | None]
    counts: dict[str, int] = Field(default_factory=dict)
    gates: tuple[str, ...] = ()
    reasons: tuple[str, ...] = ()
    rework: int = 0
    scenario: bool = False

    @model_validator(mode="after")
    def bounded(self) -> Self:
        if not self.event.tzinfo or not self.processed.tzinfo:
            raise ValueError("timezone required")
        for key, v in self.values.items():
            if v is None:
                continue
            if (
                key in BINARY
                and v not in (0, 1)
                or key == "score"
                and not 0 <= v <= 100
                or key == "latency"
                and v < 0
            ):
                raise ValueError("invalid metric")
        return self

    @property
    def compatibility(self) -> tuple[object, ...]:
        return (
            self.population,
            self.rubric,
            self.partition,
            self.mode,
            self.level,
            self.scenario,
        )

    @property
    def configuration_key(self) -> tuple[object, ...]:
        return (
            self.role,
            self.provider,
            self.model,
            self.version,
            self.instruction,
            self.configuration,
            self.index,
            bool(self.workflow),
        )

    def value(self, key: str) -> float | None:
        return self.values.get(key)


def signal(
    rows: list[Observation],
    metric: str,
    method: str,
    action: str,
    severity: str,
    **details: Any,
) -> Report:
    data = {
        "roles": sorted({r.role for r in rows}),
        "metric": metric,
        "method": method,
        "severity": severity,
        "recommendation": action,
        "n": len(rows),
        "evaluations": sorted({r.id for r in rows}),
        "statistical_significance": None,
        "practical_significance": None,
        "confidence": None,
        "limitations": "Investigative signal only. No causal inference.",
        **details,
    }
    return {"finding_id": fingerprint(data), **data}
