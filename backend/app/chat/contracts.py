from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ThreadCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str | None = Field(default=None, min_length=1, max_length=200)


class ThreadView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    title: str | None
    created_at: datetime
    updated_at: datetime


class TextPart(BaseModel):
    type: Literal["text"] = "text"
    text: str = Field(max_length=20_000)


class CitationPart(BaseModel):
    type: Literal["data-citation"] = "data-citation"
    data: dict


class UIMessage(BaseModel):
    id: str = Field(min_length=1, max_length=128)
    role: Literal["user", "assistant"]
    parts: list[TextPart | CitationPart] = Field(min_length=1, max_length=32)

    @property
    def text(self) -> str:
        return "\n".join(
            part.text for part in self.parts if isinstance(part, TextPart)
        ).strip()


class StreamRequest(BaseModel):
    thread_id: UUID = Field(alias="threadId")
    messages: list[UIMessage] = Field(min_length=1, max_length=32)

    @model_validator(mode="after")
    def require_user_input(self):
        latest = self.messages[-1]
        if latest.role != "user" or not latest.text or len(latest.text) > 20_000:
            raise ValueError(
                "The final message must contain nonempty user text of at most 20000 characters."
            )
        return self
