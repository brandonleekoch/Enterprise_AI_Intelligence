from datetime import date, datetime
from typing import Annotated, Literal, Self
from uuid import UUID, uuid4

from pydantic import Field, model_validator

from intelligence.core.contracts import Contract, Name
from intelligence.core.domain import Digest, Workflow

DEPT: dict[Workflow, str] = {
    "invoice": "Procurement",
    "reconcile": "Finance",
    "quality": "Data Management",
    "report": "Operations",
    "support": "Customer Support",
    "compliance": "Compliance",
}
type Key = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")]


class Access(Contract):
    roles: tuple[Workflow, ...] = Field(min_length=1)
    department: Name
    classification: Literal["internal", "restricted"] = "internal"
    policy: Literal["OPS-1"] = "OPS-1"


class Period(Contract):
    published: date
    effective: date
    until: date | None = None
    retroactive: bool = False

    @model_validator(mode="after")
    def valid(self) -> Self:
        if (self.until and self.until <= self.effective) or (
            self.published > self.effective and not self.retroactive
        ):
            raise ValueError("invalid policy period")
        return self


class Revision(Contract):
    document: Key
    version: int = Field(ge=1)
    supersedes: int | None = None
    period: Period

    @model_validator(mode="after")
    def chain(self) -> Self:
        if self.supersedes != (self.version - 1 or None):
            raise ValueError("broken revision chain")
        return self


class Metadata(Contract):
    title: Name
    kind: Name
    access: Access
    authority: int = Field(ge=0, le=3)
    topic: Key
    position: Key = "standard"


class Document(Contract):
    revision: Revision
    metadata: Metadata
    format: Literal["txt", "md", "json", "pdf"]
    checksum: Digest

    @property
    def key(self) -> str:
        return f"{self.revision.document}.{self.revision.version}"


class Catalog(Contract):
    corpus: Literal["kb-1"] = "kb-1"
    documents: tuple[Document, ...] = Field(max_length=20000)


class Section(Contract):
    heading: Name
    start: int
    end: int


class Chunking(Contract):
    strategy: Literal["fixed", "sentence", "paragraph", "section"] = "section"
    size: int = Field(default=640, ge=64, le=4096)
    overlap: int = Field(default=32, ge=0)

    @model_validator(mode="after")
    def check(self) -> Self:
        if self.overlap >= self.size:
            raise ValueError("overlap too large")
        return self


class Citation(Contract):
    revision: Revision
    section: Section
    start: int
    end: int
    content_hash: Digest
    chunk: Digest
    checksum: Digest
    ingested: datetime


class Chunk(Contract):
    citation: Citation
    text: str = Field(min_length=1)
    metadata: Metadata


class Space(Contract):
    provider: Literal["hash-test", "ollama", "openai"] = "hash-test"
    model: Name = "bucket"
    revision: Name = "1"
    dimensions: int = Field(default=128, ge=2, le=8192)
    normalization: Literal["L2"] = "L2"


class Embedding(Contract):
    space: Space
    generated: datetime
    checksum: Digest
    vector: tuple[float, ...]
    tokens: int | None = None

    @model_validator(mode="after")
    def normalized(self) -> Self:
        import math

        if len(self.vector) != self.space.dimensions or not math.isclose(
            math.hypot(*self.vector), 1.0, abs_tol=1e-6
        ):
            raise ValueError("invalid embedding space")
        return self


class Event(Contract):
    index: Digest
    updated: int
    removed: int
    duplicates: int
    chunks: int
    timestamp: datetime


class Filters(Contract):
    role: Workflow
    at: date
    cutoff: date
    document: Key | None = None
    version: int | None = Field(default=None, ge=1)
    kind: Name | None = None


class Search(Contract):
    query: str = Field(min_length=1, max_length=512, pattern=r"\S")
    filters: Filters
    mode: Literal["keyword", "vector", "hybrid", "rerank"] = "rerank"
    k: int = Field(default=5, ge=1, le=30)
    context_bytes: int = Field(default=1800, ge=1, le=16384)


class Trace(Contract):
    request: UUID = Field(default_factory=uuid4)
    workflow: UUID | None = None
    run: UUID | None = None
    index: Digest
    corpus: Literal["kb-1"] = "kb-1"
    retriever: Literal["ir-1"] = "ir-1"
    mode: Name
    k: int
    limit: int
    filters: Filters
    space: Space
    query_tokens: int | None
    candidates: int
    selected_bytes: int
    elapsed_ms: float
    conflicts: tuple[str, ...]
    citations: tuple[Citation, ...]
    abstain: bool


class Hits(Contract):
    trace: Trace
    chunks: tuple[Chunk, ...]


class Claim(Contract):
    kind: Literal["interpretation", "excerpt"]
    text: Name
    citation: Digest


class Answer(Contract):
    guidance_version: Literal["rag-1"] = "rag-1"
    trace: Trace
    conclusion: Name
    claims: tuple[Claim, ...]
    limitations: Name
    uncertainty: str | None
    action: Name
    review: bool
