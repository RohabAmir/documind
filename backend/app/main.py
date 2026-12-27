"""FastAPI application factory."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import app.models  # noqa: F401  (register models on Base.metadata)
from app.api.routes import documents, health, organizations, ready, search, version
from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.logging_config import configure_logging
from app.core.request_id import RequestIDMiddleware
from app.db.session import Base, engine
from app.llm.embeddings import HashingEmbedder
from app.services.vector_store import InMemoryVectorStore


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Temporary until Alembic migrations land (see ROADMAP.md).
    Base.metadata.create_all(bind=engine)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings)
    app = FastAPI(title=settings.app_name, version=settings.app_version, lifespan=lifespan)
    # Offline embedder and in-memory store until a configured embedding provider and a
    # persistent vector store exist (see ROADMAP.md). Both live on app.state so tests get a fresh
    # store per app.
    embedder = HashingEmbedder()
    app.state.embedder = embedder
    app.state.vector_store = InMemoryVectorStore(dimensions=embedder.dimensions)
    register_exception_handlers(app)
    app.add_middleware(RequestIDMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    for module in (health, ready, version, organizations, documents, search):
        app.include_router(module.router, prefix="/api/v1")
    return app


app = create_app()
