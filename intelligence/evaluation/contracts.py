from typing import Annotated
from uuid import UUID

from pydantic import Field

from intelligence.core.contracts import Contract, Evidence, Execution, Identity


class Evaluation(Contract):
    run_id: UUID
    evaluator: Identity
    criterion: Identity
    score: float = Field(ge=0, le=1, strict=True)
    evidence: Annotated[tuple[Evidence, ...], Field(min_length=1)]

    def check_against(self, run: Execution, *, authorized: frozenset[Identity]) -> None:
        if (
            self.run_id != run.run_id
            or self.evaluator not in authorized
            or self.evaluator.name == run.agent.name
        ):
            raise ValueError("unrelated run or unauthorized evaluator")
