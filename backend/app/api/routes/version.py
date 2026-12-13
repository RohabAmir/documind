from fastapi import APIRouter

from app.api.deps import AppSettings

router = APIRouter(tags=["version"])


@router.get("/version")
def version(settings: AppSettings) -> dict:
    return {"version": settings.app_version, "git_sha": settings.git_sha}
