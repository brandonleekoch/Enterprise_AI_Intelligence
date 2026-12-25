"""Finite structured recommendations over fixed, trusted model endpoints."""

import json
import os
from time import monotonic
from typing import Any, Literal, Self

import httpx
from jsonschema import Draft202012Validator, ValidationError
from pydantic import Field, model_validator

from intelligence.agents.schema import Strict
from intelligence.core.contracts import Failure, ModelId, Usage
from intelligence.providers.base import ProviderError, Request, Response


class Settings(Strict):
    provider: Literal["mock", "ollama", "openai"] = "mock"
    model: str | None = Field(default=None, pattern=r"^[a-zA-Z0-9._:/-]{1,128}$")
    live: bool = False
    timeout: float = Field(default=15, gt=0, le=120)
    retries: int = Field(default=1, ge=0, le=3)
    requests: int = Field(default=12, ge=1, le=1000)
    input_rate: int | None = Field(default=None, ge=0)
    output_rate: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def configured(self) -> Self:
        if self.provider != "mock" and not (self.model and self.live):
            raise ValueError("provide an explicit model and opt into live inference")
        if self.provider == "mock" and (self.model or self.live):
            raise ValueError("the mock uses its own fixed identity")
        if (self.input_rate is None) != (self.output_rate is None):
            raise ValueError("configure both prices or neither")
        return self

    @property
    def identity(self) -> ModelId:
        return ModelId(provider=self.provider, model=self.model or "ops-sim-v1")


def failure(reason: str) -> ProviderError:
    return ProviderError(
        Failure.model_validate(
            {
                "category": reason,
                "retryable": reason in ("timeout", "rate_limit", "unavailable"),
            }
        )
    )


class Adapter:
    def __init__(
        self,
        settings: Settings,
        *,
        fixture: httpx.MockTransport | None = None,
        faults: tuple[str, ...] = (),
    ):
        self.settings = settings
        self.fixture = fixture
        self.faults = list(faults)
        self.remaining = settings.requests

    def generate(self, request: Request) -> Response:
        if request.model != self.settings.identity or self.remaining <= 0:
            raise failure("invalid_request")
        self.remaining -= 1
        start = monotonic()
        s = self.settings
        if s.provider == "mock":
            issue = self.faults.pop(0) if self.faults else ""
            if issue and issue != "malformed":
                raise failure(issue)
            schema: Any = request.output_schema
            output = {
                k: v["enum"][0] for k, v in schema["properties"].items() if "enum" in v
            }
            if "citation" in output:
                data = json.loads(request.prompt)
                passage = data["passages"][output["citation"]]
                output["excerpt"] = passage.split("\n")[-1][:300]
                output["interpretation"] = (
                    f"Check {output['focus']} against {passage.splitlines()[0][:120]} before proceeding."
                )
            if issue == "malformed":
                output = {"action": "invented"}
            usage = Usage(
                input_tokens=len(request.prompt.split()),
                output_tokens=len(json.dumps(output).split()),
                latency_ms=0,
                estimated_micro_usd=0,
            )
            model = request.model
        else:
            raw = self._post(request)
            try:
                if s.provider == "openai":
                    content = raw["choices"][0]["message"]["content"]
                    incoming = raw["usage"]["prompt_tokens"]
                    outgoing = raw["usage"]["completion_tokens"]
                else:
                    content = raw["message"]["content"]
                    incoming = raw["prompt_eval_count"]
                    outgoing = raw["eval_count"]
                output = json.loads(content)
                model = ModelId(provider=s.provider, model=raw["model"])
                if type(incoming) is not int or type(outgoing) is not int:
                    raise ValueError
                # Rates in USD per million tokens equal micro-USD per token.
                usage = Usage(
                    input_tokens=incoming,
                    output_tokens=outgoing,
                    estimated_micro_usd=incoming * (s.input_rate or 0)
                    + outgoing * (s.output_rate or 0),
                    latency_ms=int(1000 * (monotonic() - start)),
                )
            except (ValueError, IndexError, TypeError, KeyError):
                raise failure("invalid_output") from None
        try:
            Draft202012Validator(request.output_schema).validate(output)
        except ValidationError:
            raise failure("invalid_output") from None
        return Response(model=model, output=output, usage=usage)

    def _post(self, request: Request) -> dict[str, Any]:
        s = self.settings
        headers = {}
        body: dict[str, Any] = {
            "model": s.model,
            "messages": [{"role": "user", "content": request.prompt}],
            "stream": False,
        }
        fields = request.output_schema.get("required")
        rag = isinstance(fields, list) and "citation" in fields
        executive = isinstance(fields, list) and "executive_choice" in fields
        if s.provider == "ollama":
            url = "http://127.0.0.1:11434/api/chat"
            body["format"] = request.output_schema
            if rag or executive:
                body["options"] = {"num_predict": 128 if executive else 512}
        else:
            url = "https://api.openai.com/v1/chat/completions"
            key = os.getenv("OPENAI_API_KEY") if self.fixture is None else "fixture"
            if not key:
                raise failure("auth")
            headers["Authorization"] = "Bearer " + key
            if rag or executive:
                body["max_completion_tokens"] = 128 if executive else 512
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": "recommendation",
                    "strict": True,
                    "schema": request.output_schema,
                },
            }
        try:
            deadline = monotonic() + s.timeout
            with (
                httpx.Client(
                    transport=self.fixture,
                    timeout=s.timeout,
                    trust_env=False,
                    follow_redirects=False,
                ) as client,
                client.stream("POST", url, headers=headers, json=body) as r,
            ):
                if r.status_code in (401, 403):
                    raise failure("auth")
                if r.status_code == 429:
                    raise failure("rate_limit")
                if r.status_code in (408, 504):
                    raise failure("timeout")
                if not r.is_success:
                    raise failure(
                        "unavailable" if r.status_code >= 500 else "invalid_request"
                    )
                data = bytearray()
                for chunk in r.iter_bytes():
                    if monotonic() > deadline:
                        raise failure("timeout")
                    if len(data) + len(chunk) > 65536:
                        raise failure("invalid_output")
                    data.extend(chunk)
                result = json.loads(data)
                if not isinstance(result, dict):
                    raise failure("invalid_output")
                return result
        except httpx.TimeoutException:
            raise failure("timeout") from None
        except httpx.HTTPError:
            raise failure("unavailable") from None
        except (TypeError, ValueError):
            raise failure("invalid_output") from None
