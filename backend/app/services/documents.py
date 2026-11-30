"""Document ingestion: decode, chunk and persist an uploaded file."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import Document, DocumentChunk, Organization
from app.services.chunking import chunk_text

SUPPORTED_TYPES = {"text/plain", "text/markdown", "text/x-markdown"}


class IngestionError(ValueError):
    pass


def ingest_text_document(
    db: Session,
    org: Organization,
    *,
    filename: str,
    content_type: str,
    data: bytes,
    settings: Settings,
    title: str | None = None,
) -> Document:
    if content_type not in SUPPORTED_TYPES and not filename.lower().endswith((".txt", ".md")):
        raise IngestionError(f"unsupported file type: {content_type}")
    if len(data) > settings.max_upload_bytes:
        raise IngestionError("file too large")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise IngestionError("file must be UTF-8 text") from exc
    if not text.strip():
        raise IngestionError("file is empty")

    doc = Document(
        organization_id=org.id,
        title=title or filename.rsplit(".", 1)[0],
        filename=filename,
        content_type=content_type,
        size_bytes=len(data),
    )
    pieces = chunk_text(text, settings.chunk_size, settings.chunk_overlap)
    doc.chunks = [DocumentChunk(position=i, content=c) for i, c in enumerate(pieces)]
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


def count_chunks(db: Session, document_id: int) -> int:
    stmt = select(func.count()).where(DocumentChunk.document_id == document_id)
    return db.scalar(stmt) or 0
