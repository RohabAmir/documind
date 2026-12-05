"""Organization queries shared by the routes."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Organization


def list_organizations(db: Session, *, limit: int, offset: int) -> tuple[list[Organization], int]:
    """Return one page of organizations (oldest first) and the total count."""
    total = db.scalar(select(func.count()).select_from(Organization))
    stmt = select(Organization).order_by(Organization.id).limit(limit).offset(offset)
    return list(db.scalars(stmt)), total or 0
