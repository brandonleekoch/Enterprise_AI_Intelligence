from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    StringConstraints,
    model_validator,
)

type Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
type Count = Annotated[int, Field(strict=True, ge=0)]
type Payload = dict[str, JsonValue]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)
    schema_version: Literal["1"] = "1"


class Identity(Contract):
    name: Name
    version: Name


class Task(Contract):
    task_id: UUID
    instruction: Name


class Evidence(Contract):
    uri: Name
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class Approval(Contract):
    action: Name
    required_role: Name


class ToolCall(Contract):
    tool: Identity
    status: Literal["denied", "failed", "succeeded"]
    arguments_digest: str = Field(pattern=r"^[0-9a-f]{64}$")


class AuditEvent(Contract):
    run_id: UUID
    actor: Identity
    at: AwareDatetime
    action: Name


class Usage(Contract):
    input_tokens: Count
    output_tokens: Count
    estimated_micro_usd: Count
    latency_ms: Count


class ModelId(Contract):
    provider: Name
    model: Name


class Failure(Contract):
    category: Literal[
        "timeout",
        "rate_limit",
        "auth",
        "invalid_output",
        "unavailable",
        "invalid_request",
    ]
    retryable: bool


class Execution(Contract):
    run_id: UUID
    task: Task
    agent: Identity
    model: ModelId
    usage: Usage
    status: Literal["succeeded", "failed", "awaiting_approval"]
    output: Payload | None = None
    error: Failure | None = None
    approval: Approval | None = None
    evidence: tuple[Evidence, ...] = ()
    tools: tuple[ToolCall, ...] = ()

    @model_validator(mode="after")
    def check_state(self) -> Self:
        for state, value in (
            ("succeeded", self.output),
            ("failed", self.error),
            ("awaiting_approval", self.approval),
        ):
            if (self.status == state) != (value is not None):
                raise ValueError(f"inconsistent payload for {state}")
        return self
