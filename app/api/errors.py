"""Centralized exception handlers and request-id middleware."""
from __future__ import annotations

import logging
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.schemas import ErrorBody, ErrorResponse

logger = logging.getLogger("app.errors")


def new_request_id() -> str:
    return "req-" + uuid.uuid4().hex[:12]


def _envelope(code: str, message: str, request_id: str) -> ErrorResponse:
    return ErrorResponse(error=ErrorBody(code=code, message=message, request_id=request_id))


def _request_id(request: Request) -> str:
    rid = getattr(request.state, "request_id", None)
    if isinstance(rid, str):
        return rid
    return new_request_id()


def register_exception_handlers(app: FastAPI) -> None:
    @app.middleware("http")
    async def attach_request_id(request: Request, call_next):  # type: ignore[no-untyped-def]
        request.state.request_id = new_request_id()
        response = await call_next(request)
        response.headers["X-Request-Id"] = request.state.request_id
        return response

    @app.exception_handler(RequestValidationError)
    async def _validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        rid = _request_id(request)
        first = exc.errors()[0] if exc.errors() else {"msg": "validation failed"}
        msg = str(first.get("msg", "validation failed"))
        return JSONResponse(
            status_code=422,
            content=_envelope("validation_error", msg, rid).model_dump(),
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        rid = _request_id(request)
        code_map = {
            400: "bad_request",
            413: "payload_too_large",
            503: "index_not_ready",
        }
        code = code_map.get(exc.status_code, "http_error")
        return JSONResponse(
            status_code=exc.status_code,
            content=_envelope(code, str(exc.detail), rid).model_dump(),
        )

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
        rid = _request_id(request)
        logger.exception("unhandled_exception request_id=%s", rid)
        return JSONResponse(
            status_code=500,
            content=_envelope("internal_error", "unexpected server error", rid).model_dump(),
        )
