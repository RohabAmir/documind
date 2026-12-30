from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile, status

from app.api.deps import AppSettings, CurrentOrg, DbSession, Store
from app.core.errors import ApiError
from app.models import Document
from app.schemas.document import (
    ChunkRead,
    DocumentDetail,
    DocumentPage,
    DocumentRead,
    DocumentRename,
)
from app.services.documents import (
    DuplicateDocumentError,
    IngestionError,
    SortField,
    SortOrder,
    count_chunks,
    delete_document,
    ingest_text_document,
    list_documents,
    rename_document,
)

router = APIRouter(prefix="/orgs/{org_slug}/documents", tags=["documents"])


def _get_doc(db: DbSession, org_id: int, document_id: int) -> Document:
    doc = db.get(Document, document_id)
    if doc is None or doc.organization_id != org_id:  # tenant isolation
        raise HTTPException(status.HTTP_404_NOT_FOUND, "document not found")
    return doc


@router.post("", response_model=DocumentRead, status_code=status.HTTP_201_CREATED)
async def upload_document(
    org: CurrentOrg,
    db: DbSession,
    settings: AppSettings,
    file: Annotated[UploadFile, File()],
    title: Annotated[str | None, Form()] = None,
) -> Document:
    data = await file.read(settings.max_upload_bytes + 1)
    try:
        return ingest_text_document(
            db,
            org,
            filename=file.filename or "upload.txt",
            content_type=file.content_type or "text/plain",
            data=data,
            settings=settings,
            title=title,
        )
    except IngestionError as exc:
        raise ApiError(status.HTTP_422_UNPROCESSABLE_CONTENT, exc.code, str(exc)) from exc
    except DuplicateDocumentError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc


@router.get("", response_model=DocumentPage)
def list_documents_endpoint(
    org: CurrentOrg,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    search: Annotated[str | None, Query(max_length=255)] = None,
    sort: Annotated[SortField, Query()] = "created_at",
    order: Annotated[SortOrder, Query()] = "desc",
) -> DocumentPage:
    docs, total = list_documents(
        db, org.id, limit=limit, offset=offset, search=search, sort=sort, order=order
    )
    return DocumentPage(
        items=[DocumentRead.model_validate(d) for d in docs],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{document_id}", response_model=DocumentDetail)
def get_document(document_id: int, org: CurrentOrg, db: DbSession) -> DocumentDetail:
    doc = _get_doc(db, org.id, document_id)
    base = DocumentRead.model_validate(doc).model_dump()
    return DocumentDetail(**base, chunk_count=count_chunks(db, doc.id))


@router.patch("/{document_id}", response_model=DocumentRead)
def rename_document_endpoint(
    document_id: int, payload: DocumentRename, org: CurrentOrg, db: DbSession
) -> Document:
    return rename_document(db, _get_doc(db, org.id, document_id), title=payload.title)


@router.get("/{document_id}/chunks", response_model=list[ChunkRead])
def list_chunks(document_id: int, org: CurrentOrg, db: DbSession):
    return _get_doc(db, org.id, document_id).chunks


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document_endpoint(
    document_id: int, org: CurrentOrg, db: DbSession, store: Store
) -> None:
    delete_document(db, store, _get_doc(db, org.id, document_id))
