from fastapi import APIRouter, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.deps import DbSession

router = APIRouter(tags=["health"])


@router.get("/ready")
def ready(db: DbSession) -> dict:
    """Readiness: 200 only when the database can serve queries, 503 otherwise.

    Unlike the liveness endpoint, a failure here means "stop sending traffic", not "restart".
    """
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "database not ready") from exc
    return {"status": "ready"}
