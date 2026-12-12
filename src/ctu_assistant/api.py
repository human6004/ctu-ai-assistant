import json
import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from http import HTTPStatus
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from psycopg import Error
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException
from starlette.middleware.base import RequestResponseEndpoint

from ctu_assistant.backend import identity
from ctu_assistant.backend.limits import Limits

logger = logging.getLogger("ctu.requests")
API_PREFIX = "/api/v1"
AUDITED = {API_PREFIX + path: name for path, name in identity.AUDITED.items()}


class Problem(BaseModel):
    type: str = "about:blank"
    title: str
    status: int
    detail: str
    request_id: str


async def problem(request: Request, exc: Exception) -> Response:
    if isinstance(exc, HTTPException):
        status, detail, headers = exc.status_code, exc.detail, exc.headers
    elif isinstance(exc, RequestValidationError):
        if request.url.path == API_PREFIX + identity.LOGIN_PATH and isinstance(exc.body, dict):
            request.state.login_email = identity.normalized_email(exc.body.get("email"))
        status, detail, headers = 422, "Dữ liệu gửi lên không hợp lệ.", None
    else:
        status, detail, headers = 500, "Hệ thống gặp lỗi. Vui lòng thử lại.", None
    return JSONResponse(
        Problem(
            title=HTTPStatus(status).phrase,
            status=status,
            detail=detail,
            request_id=request.state.request_id,
        ).model_dump(),
        status_code=status,
        headers=headers,
        media_type="application/problem+json",
    )


def create_app(dsn: str, *, origin: str = "https://localhost:8443", **limits: int) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        with ConnectionPool(
            dsn, min_size=1, max_size=6, kwargs={"row_factory": dict_row}, open=False
        ) as pool:
            app.state.pool = pool
            yield

    app = FastAPI(
        title="CTU AI Assistant",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        exception_handlers={HTTPException: problem, RequestValidationError: problem},
    )

    app.state.limits = Limits(**limits)

    @app.middleware("http")
    async def trace(request: Request, call_next: RequestResponseEndpoint) -> Response:
        request.state.request_id = str(uuid4())
        try:
            if request.method not in {"GET", "HEAD", "OPTIONS"} and (
                request.headers.get("origin") != origin
                or request.headers.get("x-ctu-client") != "web"
            ):
                raise HTTPException(403, "Yêu cầu không đến từ trang của hệ thống.")
            response = await call_next(request)
        except Exception as exc:  # noqa: BLE001 - do not serialize server exceptions or input
            response = await problem(request, exc)
        action = AUDITED.get(request.url.path)
        if action and request.method == "POST" and response.status_code >= 400:
            try:
                await run_in_threadpool(identity.audit_failure, request, action)
            except Error:
                response = await problem(request, HTTPException(503, "Không thể ghi nhật ký."))
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["Cache-Control"] = "no-store"
        logger.info(
            json.dumps({"request_id": request.state.request_id, "status": response.status_code})
        )
        return response

    errors = {"content": {"application/problem+json": {"schema": Problem.model_json_schema()}}}
    app.include_router(
        identity.router,
        prefix=API_PREFIX,
        responses={
            401: errors,
            403: errors,
            422: errors,
            429: {**errors, "headers": {"Retry-After": {"schema": {"type": "integer"}}}},
            500: errors,
            503: errors,
        },
    )
    return app


def from_env() -> FastAPI:
    logger.addHandler(logging.StreamHandler())
    logger.setLevel(logging.INFO)
    password = Path("/run/secrets/api_password").read_text().strip()
    return create_app(
        make_conninfo(host="postgres", dbname="ctu", user="ctu_api", password=password),
        origin=os.environ["WEB_ORIGIN"],
        **{
            name: int(os.environ[name.upper()])
            for name in Limits.model_fields
            if name.upper() in os.environ
        },
    )
