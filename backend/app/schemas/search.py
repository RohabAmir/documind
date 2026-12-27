from pydantic import BaseModel, Field


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    top_k: int = Field(default=5, ge=1, le=50)


class SearchHitRead(BaseModel):
    document_id: int
    position: int
    score: float


class SearchResponse(BaseModel):
    items: list[SearchHitRead]
