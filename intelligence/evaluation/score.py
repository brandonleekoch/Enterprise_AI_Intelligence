from datetime import UTC, datetime
from typing import Literal, Self
from uuid import NAMESPACE_URL, UUID, uuid5

from pydantic import Field, model_validator

from intelligence.agents.schema import fingerprint
from intelligence.core.contracts import Contract, Evidence, Identity, ModelId, Name
from intelligence.core.domain import Digest

WEIGHTS = {
    "accuracy": 30,
    "completeness": 20,
    "grounding": 15,
    "compliance": 15,
    "reliability": 10,
    "risk": 10,
}


class Rubric(Contract):
    version: Name = "ops-review-1"
    weights: dict[str, int] = Field(default_factory=lambda: WEIGHTS.copy())
    threshold: int = Field(default=90, ge=0, le=100)
    material_cents: int = Field(default=1, ge=1)

    @model_validator(mode="after")
    def valid(self) -> Self:
        if (
            self.weights.keys() != WEIGHTS.keys()
            or min(self.weights.values()) <= 0
            or sum(self.weights.values()) != 100
        ):
            raise ValueError("six positive weights totaling 100 required")
        return self


class Card(Contract):
    evaluator: Literal["independent-1"] = "independent-1"
    evaluation_id: UUID
    timestamp: datetime
    subject: UUID
    task: UUID
    workflow: UUID | None
    agent: Identity
    model: ModelId
    mode: Name
    instruction: Name
    configuration: Digest
    dataset: Literal["syn-1"] = "syn-1"
    manifest: Digest
    partition: Name
    index: Digest | None
    rubric: Rubric
    artifact_digest: Digest
    source_digest: Digest
    dimensions: dict[str, float | None]
    overall: float | None
    status: Literal["pass", "fail", "incomplete", "unverifiable"]
    findings: tuple[str, ...]
    critical: tuple[str, ...]
    human_review: bool
    evidence: tuple[Evidence, ...]
    checks: dict[str, bool | None]
    counts: dict[str, int]
    latency_ms: int
    attempts: int
    retries: int
    tokens: int | None
    micro_usd: int | None
    cost_basis: Name
    children: tuple[UUID, ...] = ()


def card(
    *,
    rubric: Rubric,
    dimensions: dict[str, float | None],
    critical: list[str],
    findings: list[str],
    checks: dict[str, bool | None],
    incomplete: bool = False,
    **values: object,
) -> Card:
    if dimensions.keys() != WEIGHTS.keys() or any(
        v is not None and not 0 <= v <= 1 for v in dimensions.values()
    ):
        raise ValueError("invalid dimensions")
    total = (
        None
        if None in dimensions.values()
        else round(
            sum(rubric.weights[k] * v for k, v in dimensions.items() if v is not None),
            6,
        )
    )
    verdict = (
        "fail"
        if critical
        else "incomplete"
        if incomplete
        else "unverifiable"
        if total is None
        else "pass"
        if total >= rubric.threshold
        else "fail"
    )
    data = {
        **values,
        "dimensions": dimensions,
        "overall": total,
        "rubric": rubric,
        "critical": sorted(set(critical)),
        "findings": sorted(set(findings)),
        "checks": checks,
        "status": verdict,
        "human_review": verdict != "pass"
        or checks.get("semantic_support", True) is None,
    }
    result = Card.model_validate(
        {**data, "timestamp": datetime.now(UTC), "evaluation_id": UUID(int=0)}
    )
    key = fingerprint(
        result.model_dump(mode="json", exclude={"timestamp", "evaluation_id"})
    )
    return result.model_copy(update={"evaluation_id": uuid5(NAMESPACE_URL, key)})
