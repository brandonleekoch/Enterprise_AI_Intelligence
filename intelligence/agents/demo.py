from hashlib import sha256
from uuid import UUID

from intelligence.core.contracts import Evidence, Execution, Identity, ModelId, Task
from intelligence.providers.base import MockProvider, Provider, Request


def execute(provider: Provider) -> Execution:
    task = Task(task_id=UUID(int=1), instruction="Synthetic ticket 001")
    request = Request(
        model=ModelId(provider="mock", model="echo-v1"),
        prompt=task.instruction,
        output_schema={
            "type": "object",
            "required": ["echo"],
            "properties": {"echo": {"type": "string"}},
            "additionalProperties": False,
        },
    )
    response = provider.generate(request)
    return Execution(
        run_id=UUID(int=2),
        agent=Identity(name="demo", version="1"),
        task=task,
        model=response.model,
        usage=response.usage,
        output=response.output,
        status="succeeded",
        evidence=(
            Evidence(
                uri="record:///task/instruction",
                sha256=sha256(task.instruction.encode()).hexdigest(),
            ),
        ),
    )


if __name__ == "__main__":
    print(execute(MockProvider()).model_dump_json(indent=2))
