from typing import Annotated, Literal

from pydantic import Field

type Workflow = Literal[
    "invoice", "reconcile", "support", "quality", "compliance", "report"
]
type Digest = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
