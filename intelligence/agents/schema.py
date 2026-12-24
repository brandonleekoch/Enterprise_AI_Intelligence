"""Versioned operational artifacts wrapping the unchanged v1 execution contract."""

import hashlib
import json
from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from intelligence.core.contracts import (
    Count,
    Execution,
    Identity,
    ModelId,
    Name,
    Payload,
)
from intelligence.core.domain import Digest, Workflow
from intelligence.retrieval.models import Answer

__all__ = [
    "Analysis",
    "Digest",
    "Finding",
    "Instruction",
    "Issue",
    "Level",
    "Outcome",
    "Recommendation",
    "Result",
    "Run",
    "Strict",
    "Workflow",
    "fingerprint",
    "sha",
]

type Outcome = Literal["confirmed", "clear", "insufficient", "conflicting"]
type Level = Literal["none", "medium", "high"]


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fingerprint(value: object) -> str:
    return sha(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    )


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)


class Instruction(Strict):
    version: Name
    workflow: Workflow
    role: Name
    tools: tuple[Name, ...]
    rules: Name
    evidence: Name
    uncertainty: Name
    escalation: Name
    prohibited: Name
    output: Name


type Issue = Literal[
    "duplicate",
    "order",
    "quantity",
    "price",
    "terms",
    "total",
    "duplicate_payment",
    "missing_invoice",
    "missing_payment",
    "unmatched",
    "amount",
    "missing",
    "schema",
    "relationship",
    "inconsistent",
    "classification",
    "conflict",
    "late",
    "unauthorized",
    "documentation",
]


class Finding(Strict):
    classification: Issue
    observed: Name
    expected: Name
    discrepancy_cents: int | None = Field(default=None, strict=True)
    severity: Literal["medium", "high"] = "medium"
    sources: tuple[Name, ...] = Field(min_length=1)
    action: Name


class Analysis(Strict):
    findings: tuple[Finding, ...]
    metrics: Payload
    summary: Name
    uncertainty: Name | None = None
    conflict: bool = False
    urgent: bool = False
    options: tuple[Name, ...] = Field(min_length=1)


class Recommendation(Strict):
    action: Name
    focus: Name


class Result(Strict):
    knowledge: Answer | None = None
    task_id: UUID
    agent: Identity
    workflow: Workflow
    outcome: Outcome
    severity: Level
    findings: tuple[Finding, ...]
    evidence: tuple[Name, ...] = Field(min_length=1)
    policy: Literal["OPS-1"]
    recommendation: Recommendation
    escalate: bool
    uncertainty: Name | None
    metrics: Payload
    summary: Name

    @model_validator(mode="after")
    def supported(self) -> Self:
        refs = set(self.evidence)
        if self.knowledge:
            k = self.knowledge
            ids = {c.chunk for c in k.trace.citations}
            if (
                k.trace.filters.role != self.workflow
                or any("kb/" + i not in refs for i in ids)
                or any(claim.citation not in ids for claim in k.claims)
                or (k.review and not self.escalate)
                or (k.trace.abstain and k.claims)
            ):
                raise ValueError("invalid knowledge provenance")
        if "policies/OPS-1" not in refs or any(
            not set(f.sources) <= refs for f in self.findings
        ):
            raise ValueError("unsupported evidence")
        if self.workflow == "compliance" and any(
            "policies/OPS-1" not in f.sources for f in self.findings
        ):
            raise ValueError("policy required")
        if (self.outcome in ("insufficient", "conflicting")) != bool(self.uncertainty):
            raise ValueError("missing uncertainty")
        if (self.outcome == "clear" and self.findings) or (
            self.outcome == "confirmed" and not self.findings
        ):
            raise ValueError("invalid outcome")
        if self.outcome != "clear" and not self.escalate:
            raise ValueError("review required")
        expected_severity = (
            "high"
            if any(f.severity == "high" for f in self.findings)
            else "medium"
            if self.findings
            else "none"
        )
        if self.severity != expected_severity:
            raise ValueError("severity inconsistent with findings")
        return self


class Run(Strict):
    version: Literal["agent-run-1"] = "agent-run-1"
    execution: Execution
    workflow: Workflow
    instruction_version: Name
    instruction_sha256: Digest
    dataset: Literal["syn-1"] = "syn-1"
    manifest_sha256: Digest
    scope_sha256: Digest
    started: datetime
    finished: datetime
    mode: Literal["simulated", "live", "fixture"]
    cost_basis: Literal["simulated", "configured", "unknown"]
    requested_model: ModelId
    provider_latency_ms: Count | None
    attempts: Count
    retries: Count
    provider_errors: tuple[str, ...]
    stage: Literal["knowledge", "tools", "analysis", "provider", "output", "complete"]
    output_sha256: Digest | None

    @model_validator(mode="after")
    def verify(self) -> Self:
        e = self.execution
        if self.finished < self.started or self.retries != max(0, self.attempts - 1):
            raise ValueError("invalid timing or retries")
        if (self.mode == "simulated") != (
            e.model.provider == "mock"
        ) or e.model.provider != self.requested_model.provider:
            raise ValueError("inconsistent provider mode")
        if (self.stage == "complete") != (
            e.status == "succeeded"
        ) or self.workflow != e.agent.name:
            raise ValueError("inconsistent workflow state")
        if e.output is not None:
            result = Result.model_validate(e.output)
            if result.knowledge:
                trace = result.knowledge.trace
                available = {item.uri: item.sha256 for item in e.evidence}
                if trace.run != e.run_id or any(
                    available.get("kb/" + c.chunk) != c.checksum
                    for c in trace.citations
                ):
                    raise ValueError("invalid retrieval trace")
            if (
                (result.task_id, result.agent, result.workflow)
                != (e.task.task_id, e.agent, self.workflow)
                or set(result.evidence) != {x.uri for x in e.evidence}
                or self.output_sha256 != fingerprint(e.output)
            ):
                raise ValueError("execution provenance mismatch")
        elif self.output_sha256 is not None:
            raise ValueError("unexpected output digest")
        return self
