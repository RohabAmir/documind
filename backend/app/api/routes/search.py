from fastapi import APIRouter, status

from app.api.deps import CurrentOrg, DbSession, Embedder, Store
from app.schemas.search import SearchHitRead, SearchRequest, SearchResponse
from app.services.organization_hybrid_search import hybrid_search_organization
from app.services.semantic_search import search_organization

router = APIRouter(prefix="/orgs", tags=["search"])


@router.post(
    "/{org_slug}/search",
    response_model=SearchResponse,
    status_code=status.HTTP_200_OK,
)
def search_documents(
    payload: SearchRequest,
    org: CurrentOrg,
    db: DbSession,
    embedder: Embedder,
    store: Store,
) -> SearchResponse:
    search = hybrid_search_organization if payload.mode == "hybrid" else search_organization
    hits = search(
        db,
        organization_id=org.id,
        query=payload.query,
        embedder=embedder,
        store=store,
        top_k=payload.top_k,
    )
    return SearchResponse(
        items=[SearchHitRead.model_validate(hit, from_attributes=True) for hit in hits]
    )
