"""Document ingestion: decode, chunk and persist an uploaded file."""

import csv
import hashlib
import json
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import Document, DocumentChunk, Organization
from app.services.chunking import chunk_text
from app.services.csv_text import csv_to_text
from app.services.html_text import html_to_text
from app.services.indexing import remove_document_chunks
from app.services.json_text import json_to_text
from app.services.vector_store import VectorStore

HTML_TYPES = {"text/html", "application/xhtml+xml"}
JSON_TYPES = {"application/json"}
SUPPORTED_TYPES = {
    "text/plain",
    "text/markdown",
    "text/x-markdown",
    "text/csv",
    "application/csv",
    *HTML_TYPES,
    *JSON_TYPES,
}
SUPPORTED_EXTENSIONS = (".txt", ".md", ".csv", ".html", ".htm", ".json")

SortField = Literal["created_at", "title", "size_bytes"]
SortOrder = Literal["asc", "desc"]
_SORT_COLUMNS = {
    "created_at": Document.created_at,
    "title": Document.title,
    "size_bytes": Document.size_bytes,
}


UNSUPPORTED_TYPE = "unsupported_type"
TOO_LARGE = "too_large"
EMPTY = "empty"
INVALID_CONTENT = "invalid_content"


class IngestionError(ValueError):
    """A file was rejected. ``code`` is a stable slug clients can branch on."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


class DuplicateDocumentError(Exception):
    """The organization already holds a document with byte-identical content."""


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
    lowered = filename.lower()
    if content_type not in SUPPORTED_TYPES and not lowered.endswith(SUPPORTED_EXTENSIONS):
        raise IngestionError(UNSUPPORTED_TYPE, f"unsupported file type: {content_type}")
    if len(data) > settings.max_upload_bytes:
        raise IngestionError(TOO_LARGE, "file too large")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise IngestionError(INVALID_CONTENT, "file must be UTF-8 text") from exc
    if not text.strip():
        raise IngestionError(EMPTY, "file is empty")
    if content_type in {"text/csv", "application/csv"} or lowered.endswith(".csv"):
        # Index each row as `column: value` lines; a header-only file renders to nothing.
        try:
            text = csv_to_text(text)
        except csv.Error as exc:
            raise IngestionError(INVALID_CONTENT, "file is not valid CSV") from exc
        if not text.strip():
            raise IngestionError(EMPTY, "file is empty")
    if content_type in HTML_TYPES or lowered.endswith((".html", ".htm")):
        # Keep the visible text only; markup and script bodies are not indexed.
        text = html_to_text(text)
        if not text.strip():
            raise IngestionError(EMPTY, "file is empty")
    if content_type in JSON_TYPES or lowered.endswith(".json"):
        # Flatten nested keys into `path: value` lines; null and empty values are not indexed.
        try:
            text = json_to_text(text)
        except (json.JSONDecodeError, RecursionError) as exc:
            raise IngestionError(INVALID_CONTENT, "file is not valid JSON") from exc
        if not text.strip():
            raise IngestionError(EMPTY, "file is empty")

    content_hash = hashlib.sha256(data).hexdigest()
    duplicate = db.scalar(
        select(Document.id)
        .where(Document.organization_id == org.id, Document.content_hash == content_hash)
        .limit(1)
    )
    if duplicate is not None:
        raise DuplicateDocumentError("an identical document already exists")

    doc = Document(
        organization_id=org.id,
        title=title or filename.rsplit(".", 1)[0],
        filename=filename,
        content_type=content_type,
        size_bytes=len(data),
        content_hash=content_hash,
        char_count=len(text),
    )
    pieces = chunk_text(text, settings.chunk_size, settings.chunk_overlap)
    doc.chunk_count = len(pieces)
    doc.chunks = [DocumentChunk(position=i, content=c) for i, c in enumerate(pieces)]
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


def rename_document(db: Session, doc: Document, *, title: str) -> Document:
    """Change the document title. The filename and content are left untouched."""
    doc.title = title
    db.commit()
    db.refresh(doc)
    return doc


def delete_document(db: Session, store: VectorStore, doc: Document) -> None:
    """Delete a document, its chunk rows, and its vectors in the store.

    The row is deleted first, so a failed commit leaves the vectors in place rather than
    orphaning the document. Semantic search already drops hits for deleted documents, so a
    failure while removing vectors afterwards is harmless to results.
    """
    document_id = doc.id
    vector_count = count_chunks(db, document_id)
    db.delete(doc)
    db.commit()
    remove_document_chunks(store, document_id, vector_count)


def count_chunks(db: Session, document_id: int) -> int:
    stmt = select(func.count()).where(DocumentChunk.document_id == document_id)
    return db.scalar(stmt) or 0


def list_documents(
    db: Session,
    org_id: int,
    *,
    limit: int,
    offset: int,
    search: str | None = None,
    sort: SortField = "created_at",
    order: SortOrder = "desc",
) -> tuple[list[Document], int]:
    """Return one page of an organization's documents and the total count.

    Defaults to newest first. ``search`` keeps only documents whose title contains it,
    case-insensitively. Ties on the sort column are broken by id in the same direction,
    so pages never overlap or skip rows.
    """
    conditions = [Document.organization_id == org_id]
    term = search.strip() if search else ""
    if term:
        conditions.append(Document.title.icontains(term, autoescape=True))

    descending = order == "desc"
    column = _SORT_COLUMNS[sort]
    stmt = (
        select(Document)
        .where(*conditions)
        .order_by(
            column.desc() if descending else column.asc(),
            Document.id.desc() if descending else Document.id.asc(),
        )
    )
    total = db.scalar(select(func.count()).select_from(Document).where(*conditions))
    return list(db.scalars(stmt.limit(limit).offset(offset))), total or 0
