from typing import Protocol

from jsonschema import Draft202012Validator, ValidationError

from intelligence.core.contracts import Contract, Failure, ModelId, Name, Payload, Usage


class Request(Contract):
    model: ModelId
    prompt: Name
    output_schema: Payload


class Response(Contract):
    model: ModelId
    output: Payload
    usage: Usage


class ProviderError(Exception):
    def __init__(self, failure: Failure):
        self.failure = failure
        super().__init__(failure.category)


class Provider(Protocol):
    def generate(self, request: Request) -> Response: ...


class MockProvider:
    def generate(self, request: Request) -> Response:
        if request.model != ModelId(provider="mock", model="echo-v1"):
            raise ProviderError(Failure(category="invalid_request", retryable=False))
        output: Payload = {"echo": request.prompt}
        try:
            Draft202012Validator(request.output_schema).validate(output)
        except ValidationError:
            raise ProviderError(
                Failure(category="invalid_output", retryable=False)
            ) from None
        return Response(
            model=request.model,
            output=output,
            usage=Usage(
                input_tokens=len(request.prompt.split()),
                output_tokens=len(request.prompt.split()),
                estimated_micro_usd=0,
                latency_ms=0,
            ),
        )
