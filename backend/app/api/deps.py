"""Shared FastAPI dependencies."""

from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.llm.embeddings import EmbeddingProvider
from app.models import Organization
from app.services.vector_store import VectorStore

DbSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]


def get_embedder(request: Request) -> EmbeddingProvider:
    """The embedder created at app startup and stored on ``app.state``."""
    return request.app.state.embedder


def get_vector_store(request: Request) -> VectorStore:
    """The vector store created at app startup and stored on ``app.state``."""
    return request.app.state.vector_store


Embedder = Annotated[EmbeddingProvider, Depends(get_embedder)]
Store = Annotated[VectorStore, Depends(get_vector_store)]


def get_organization(org_slug: str, db: DbSession) -> Organization:
    org = db.scalar(select(Organization).where(Organization.slug == org_slug))
    if org is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "organization not found")
    return org


CurrentOrg = Annotated[Organization, Depends(get_organization)]
