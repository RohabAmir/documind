from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    slug: str = Field(min_length=2, max_length=64, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


class OrganizationRename(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class OrganizationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    created_at: datetime


class OrganizationStats(BaseModel):
    document_count: int
    total_bytes: int
    total_chunks: int


class OrganizationPage(BaseModel):
    items: list[OrganizationRead]
    total: int
    limit: int
    offset: int
