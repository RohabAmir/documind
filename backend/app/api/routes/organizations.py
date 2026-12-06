from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

from app.api.deps import CurrentOrg, DbSession
from app.models import Organization
from app.schemas.organization import (
    OrganizationCreate,
    OrganizationPage,
    OrganizationRead,
    OrganizationRename,
)
from app.services.organizations import list_organizations, rename_organization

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


@router.get("", response_model=OrganizationPage)
def list_organizations_endpoint(
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> OrganizationPage:
    orgs, total = list_organizations(db, limit=limit, offset=offset)
    return OrganizationPage(
        items=[OrganizationRead.model_validate(o) for o in orgs],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{org_slug}", response_model=OrganizationRead)
def get_organization(org: CurrentOrg) -> Organization:
    return org


@router.patch("/{org_slug}", response_model=OrganizationRead)
def rename_organization_endpoint(
    payload: OrganizationRename, org: CurrentOrg, db: DbSession
) -> Organization:
    return rename_organization(db, org, name=payload.name)
