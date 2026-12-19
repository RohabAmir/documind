"""Global exception handlers: every error response uses the same JSON body.

    {"error": {"code": "not_found", "message": "document not found", "request_id": "..."}}

``code`` is a stable, machine-readable slug derived from the HTTP status phrase. Unexpected
exceptions become a 500 with a generic message, and the traceback is logged rather than leaked.
"""

import logging
from http import HTTPStatus

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


def error_body(code: str, message: str, request_id: str | None) -> dict:
    return {"error": {"code": code, "message": message, "request_id": request_id}}


class ApiError(Exception):
    """A domain error whose body carries its own stable, machine-readable ``code``.

    Use it when the HTTP status alone is too coarse, e.g. a 422 that clients must tell apart
    (`unsupported_type` vs `too_large`).
    """

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def _code_for_status(status_code: int) -> str:
    try:
        return HTTPStatus(status_code).phrase.lower().replace(" ", "_")
    except ValueError:
        return "error"


async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    message = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
    return JSONResponse(
        error_body(_code_for_status(exc.status_code), message, _request_id(request)),
        status_code=exc.status_code,
        headers=exc.headers,
    )


async def api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
    return JSONResponse(
        error_body(exc.code, exc.message, _request_id(request)),
        status_code=exc.status_code,
    )


async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    first = exc.errors()[0] if exc.errors() else {}
    location = ".".join(str(part) for part in first.get("loc", ()) if part != "body")
    message = f"{location}: {first['msg']}" if location and "msg" in first else "invalid request"
    return JSONResponse(
        error_body("validation_error", message, _request_id(request)),
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    request_id = _request_id(request)
    logger.exception("unhandled error", extra={"request_id": request_id})
    # This handler sits outside RequestIDMiddleware, so set the header explicitly.
    headers = {"X-Request-ID": request_id} if request_id else None
    return JSONResponse(
        error_body("internal_server_error", "internal server error", request_id),
        status_code=HTTPStatus.INTERNAL_SERVER_ERROR,
        headers=headers,
    )


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(ApiError, api_error_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
