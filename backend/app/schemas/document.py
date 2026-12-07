from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class DocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    organization_id: int
    title: str
    filename: str
    content_type: str
    size_bytes: int
    status: str
    created_at: datetime


class DocumentRename(BaseModel):
    title: str = Field(min_length=1, max_length=255)


class ChunkRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    position: int
    content: str


class DocumentDetail(DocumentRead):
    chunk_count: int


class DocumentPage(BaseModel):
    items: list[DocumentRead]
    total: int
    limit: int
    offset: int
