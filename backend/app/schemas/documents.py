from uuid import UUID

from pydantic import BaseModel, Field


class DocumentUploadResponse(BaseModel):
    id: UUID
    status: str
    title: str
    page_count: int | None = None


class DocumentStatus(BaseModel):
    id: UUID
    status: str = Field(description="uploaded, processing, ready, or failed")
    page_count: int | None = None
