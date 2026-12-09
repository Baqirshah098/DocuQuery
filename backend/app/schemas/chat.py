from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class ChatAskRequest(BaseModel):
    question: str = Field(min_length=1)
    document_id: UUID | None = None
    session_id: UUID | None = None


class Citation(BaseModel):
    document_id: UUID
    document_title: str
    page_number: int = Field(ge=1)
    quote: str = Field(min_length=1)


class ChatAskResponse(BaseModel):
    session_id: UUID
    answer: str
    citations: list[Citation]


class ChatSession(BaseModel):
    id: UUID
    title: str | None = None
    created_at: datetime


class ChatMessage(BaseModel):
    id: UUID
    session_id: UUID
    role: str
    content: str
    citations: list[Citation] = Field(default_factory=list)
    created_at: datetime
