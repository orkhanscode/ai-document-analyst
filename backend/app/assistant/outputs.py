from uuid import UUID

from pydantic import BaseModel, Field


class Citation(BaseModel):
    citation_index: int = Field(ge=1)
    chunk_id: UUID
    excerpt: str = Field(min_length=1, max_length=3000)


class GroundedAnswer(BaseModel):
    answer: str = Field(min_length=1, max_length=16000)
    citations: list[Citation] = Field(default_factory=list, max_length=20)
    insufficient_evidence: bool = False


class GroundingVerdict(BaseModel):
    supported: bool
    unsupported_claims: list[str] = Field(default_factory=list)
