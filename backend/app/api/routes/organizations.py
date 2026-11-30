from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.api.deps import CurrentOrg, DbSession
from app.models import Organization
from app.schemas.organization import OrganizationCreate, OrganizationRead

router = APIRouter(prefix="/orgs", tags=["organizations"])


@router.post("", response_model=OrganizationRead, status_code=status.HTTP_201_CREATED)
def create_organization(payload: OrganizationCreate, db: DbSession) -> Organization:
    if db.scalar(select(Organization).where(Organization.slug == payload.slug)):
        raise HTTPException(status.HTTP_409_CONFLICT, "slug already taken")
    org = Organization(name=payload.name, slug=payload.slug)
    db.add(org)
    db.commit()
    db.refresh(org)
    return org


@router.get("", response_model=list[OrganizationRead])
def list_organizations(db: DbSession) -> list[Organization]:
    return list(db.scalars(select(Organization).order_by(Organization.id)))


@router.get("/{org_slug}", response_model=OrganizationRead)
def get_organization(org: CurrentOrg) -> Organization:
    return org
