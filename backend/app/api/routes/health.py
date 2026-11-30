from fastapi import APIRouter
from sqlalchemy import text

from app.api.deps import AppSettings, DbSession

router = APIRouter(tags=["health"])


@router.get("/health")
def health(db: DbSession, settings: AppSettings) -> dict:
    db.execute(text("SELECT 1"))
    return {"status": "ok", "app": settings.app_name, "environment": settings.environment}
