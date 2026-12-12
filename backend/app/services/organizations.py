"""Organization queries shared by the routes."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Document, Organization


def organization_stats(db: Session, org: Organization) -> tuple[int, int, int]:
    """Return (document count, total bytes, total chunks) for one organization.

    Chunk totals come from the ``chunk_count`` column, so documents ingested before that
    column existed (NULL) contribute nothing to the chunk total.
    """
    stmt = select(
        func.count(Document.id),
        func.coalesce(func.sum(Document.size_bytes), 0),
        func.coalesce(func.sum(Document.chunk_count), 0),
    ).where(Document.organization_id == org.id)
    doc_count, total_bytes, total_chunks = db.execute(stmt).one()
    return int(doc_count), int(total_bytes), int(total_chunks)


def rename_organization(db: Session, org: Organization, *, name: str) -> Organization:
    """Change the display name. The slug stays fixed because it is the public identifier."""
    org.name = name
    db.commit()
    db.refresh(org)
    return org


def list_organizations(db: Session, *, limit: int, offset: int) -> tuple[list[Organization], int]:
    """Return one page of organizations (oldest first) and the total count."""
    total = db.scalar(select(func.count()).select_from(Organization))
    stmt = select(Organization).order_by(Organization.id).limit(limit).offset(offset)
    return list(db.scalars(stmt)), total or 0
