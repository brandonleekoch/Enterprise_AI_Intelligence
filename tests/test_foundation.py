import asyncio
from hashlib import sha256
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError

from intelligence.agents.demo import execute
from intelligence.api.main import app
from intelligence.core.config import Settings
from intelligence.core.contracts import AuditEvent, Execution, Identity, ToolCall
from intelligence.evaluation.contracts import Evaluation
from intelligence.providers.base import MockProvider, ProviderError, Request

run = execute(MockProvider())
reviewer = Identity(name="reviewer", version="1")
review = Evaluation(
    run_id=run.run_id,
    evaluator=reviewer,
    criterion=Identity(name="exact", version="1"),
    score=1.0,
    evidence=run.evidence,
)


def test_demo() -> None:
    assert Execution.model_validate_json(run.model_dump_json()) == execute(
        MockProvider()
    )
    assert run.output == {"echo": run.task.instruction}
    assert run.evidence[0].sha256 == sha256(run.task.instruction.encode()).hexdigest()
    assert run.usage.estimated_micro_usd == 0


@pytest.mark.parametrize(
    "patch",
    [
        {"schema_version": "2"},
        {"correct": True},
        {"status": "failed"},
        {"usage": {**run.usage.model_dump(), "input_tokens": -1}},
        {"approval": {"action": "send", "required_role": "owner"}},
    ],
)
def test_invalid_execution(patch: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        Execution.model_validate({**run.model_dump(), **patch})


def test_pending_and_failure() -> None:
    base = {**run.model_dump(), "output": None}
    Execution.model_validate(
        {
            **base,
            "status": "awaiting_approval",
            "approval": {"action": "send", "required_role": "owner"},
        }
    )
    Execution.model_validate(
        {
            **base,
            "status": "failed",
            "error": {"category": "timeout", "retryable": True},
        }
    )
    with pytest.raises(ValidationError):
        AuditEvent.model_validate(
            {
                "run_id": run.run_id,
                "actor": reviewer,
                "action": "read",
                "at": "2025-01-01T00:00:00",
            }
        )
    ToolCall(tool=reviewer, status="denied", arguments_digest=run.evidence[0].sha256)


@pytest.mark.parametrize(
    "patch",
    [
        {"score": 1.1},
        {"evidence": []},
        {"criterion": {}},
        {"evaluator": {"name": "reviewer"}},
    ],
)
def test_invalid_review(patch: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        Evaluation.model_validate({**review.model_dump(), **patch})


def test_independence() -> None:
    Evaluation.model_validate_json(review.model_dump_json()).check_against(
        run, authorized=frozenset([reviewer])
    )
    with pytest.raises(ValueError):
        review.check_against(run, authorized=frozenset())
    for candidate in (
        review.model_copy(update={"run_id": UUID(int=3)}),
        review.model_copy(
            update={"evaluator": Identity(name=run.agent.name, version="2")}
        ),
    ):
        with pytest.raises(ValueError):
            candidate.check_against(run, authorized=frozenset([candidate.evaluator]))


def test_schema_failure() -> None:
    with pytest.raises(ProviderError) as exc:
        MockProvider().generate(
            Request(model=run.model, prompt="test", output_schema={"type": "array"})
        )
    assert exc.value.failure.category == "invalid_output"


def test_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("EAI_LOG_LEVEL", raising=False)
    assert Settings.load().log_level == "INFO"
    monkeypatch.setenv("EAI_LOG_LEVEL", "ERROR")
    assert Settings.load().log_level == "ERROR"
    monkeypatch.setenv("EAI_LOG_LEVEL", "invalid")
    with pytest.raises(ValidationError):
        Settings.load()


def test_probes() -> None:
    async def probe() -> None:
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            for path, status in [("/health", "ok"), ("/ready", "ready")]:
                response = await client.get(path)
                assert response.status_code == 200
                assert response.json()["status"] == status

    asyncio.run(probe())
