from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class SearchFilters(BaseModel):
    ticker: str | None = Field(default=None, max_length=16)
    fiscal_years: list[int] | None = Field(default=None, max_length=10)
    form: str | None = Field(default=None, max_length=20)


class Passage(BaseModel):
    chunk_id: UUID
    text: str
    ticker: str
    form: str
    filing_date: str
    fiscal_year: int | None
    source_url: str
    metadata: dict[str, Any] = Field(default_factory=dict)
