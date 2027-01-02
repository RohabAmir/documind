from typing import Literal

from pydantic import BaseModel, Field


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    top_k: int = Field(default=5, ge=1, le=50)
    # "semantic" ranks by embedding similarity (cosine scores); "hybrid" fuses vector and
    # keyword rankings with reciprocal rank fusion (RRF scores). The default keeps existing
    # callers unchanged.
    mode: Literal["semantic", "hybrid"] = "semantic"


class SearchHitRead(BaseModel):
    chunk_id: int
    document_id: int
    position: int
    content: str
    score: float


class SearchResponse(BaseModel):
    items: list[SearchHitRead]
