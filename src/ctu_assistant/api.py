import asyncio
import json
import logging
import os
import re
from base64 import b64decode
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import ExitStack, asynccontextmanager
from datetime import date
from functools import partial
from http import HTTPStatus
from pathlib import Path
from typing import Any
from uuid import uuid4
from zoneinfo import ZoneInfo

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from neo4j import Driver, GraphDatabase
from psycopg import Error
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException
from starlette.middleware.base import RequestResponseEndpoint
from starlette.middleware.cors import CORSMiddleware

from ctu_assistant import endpoints, model_config, registry
from ctu_assistant.ai import long_term, memory
from ctu_assistant.ai.retrieval import BudgetConfig, RetrievalConfig
from ctu_assistant.ai.runtime import DEFAULT_MODEL_TIMEOUT, Runtime
from ctu_assistant.backend import (
    accounts,
    conversations,
    feedback,
    identity,
    knowledge,
    model_settings,
    operations,
    releases,
)
from ctu_assistant.backend.events import DEFAULT_HEARTBEAT_SECONDS, Problem
from ctu_assistant.backend.limits import Limits
from ctu_assistant.graph import explore, schema
from ctu_assistant.graph.control import credentials
from ctu_assistant.graph.queries import prepare_reads
from ctu_assistant.models import ChatModelPort, EmbeddingPort, RerankerPort, ToolModel

logger = logging.getLogger("ctu.requests")
API_PREFIX = "/api/v1"
AUDITED = {API_PREFIX + path: name for path, name in identity.AUDITED.items()}
AUDITED[API_PREFIX + releases.JOBS] = "create_build"
AUDITED[API_PREFIX + model_settings.PATH] = "change_config"

ANDROID_ORIGIN = "https://ctu.localhost"
NATIVE_AUTH = {"/auth/login", "/auth/refresh", "/auth/logout", "/me/session-key"}


def check_channel(request: Request, web_origin: str) -> None:
    headers = request.headers
    origin = headers.get("origin")
    path = request.url.path.removeprefix(API_PREFIX)
    if origin == ANDROID_ORIGIN:
        personal = path in {
            "/me",
            "/me/terms",
            "/me/password",
            "/me/preferences",
            "/me/units",
            "/me/conversations/export",
            "/me/memories",
            "/conversations",
            "/requests/reconcile",
        } or path.startswith(("/conversations/", "/runs/", "/me/memories/"))
        if (
            personal
            and "cookie" not in headers
            and "x-ctu-refresh" not in headers
            and (request.method == "OPTIONS" or identity.is_android(request))
        ):
            return
        raise HTTPException(403, "Yêu cầu WebView không hợp lệ.")
    if identity.is_android(request):
        # Only native HTTPS calls can rotate or present the refresh secret.
        if origin is None and path in NATIVE_AUTH and "cookie" not in headers:
            return
        raise HTTPException(403, "Yêu cầu Android không hợp lệ.")
    if "x-ctu-refresh" in headers or (
        request.method not in {"GET", "HEAD", "OPTIONS"}
        and (origin != web_origin or headers.get("x-ctu-client") not in {"web", "mobile-web"})
    ):
        raise HTTPException(403, "Yêu cầu không đến từ trang của hệ thống.")


async def problem(request: Request, exc: Exception) -> Response:
    if isinstance(exc, HTTPException):
        status, detail, headers = exc.status_code, exc.detail, exc.headers
    elif isinstance(exc, RequestValidationError):
        if request.url.path in {
            API_PREFIX + identity.LOGIN_PATH,
            API_PREFIX + accounts.USERS,
        } and isinstance(exc.body, dict):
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


def create_app(
    dsn: str,
    *,
    message_key: bytes,
    session_key: bytes,
    model_cipher: AESGCM | None = None,
    origin: str = "https://localhost:8443",
    source_root: Path | None = None,
    automatic_memory: bool = False,
    model: ChatModelPort | None = None,
    embeddings: EmbeddingPort | None = None,
    graphs: Mapping[str, Driver] | None = None,
    reranker: RerankerPort | None = None,
    retrieval_config: RetrievalConfig | None = None,
    budget_config: BudgetConfig | None = None,
    memory_journal: Path = Path("/var/lib/ctu-deletions/memory.jsonl"),
    event_ttl: int = 30,
    concurrency: int = 1,
    queue_size: int = 4,
    queue_timeout: float = 30,
    heartbeat_seconds: float = DEFAULT_HEARTBEAT_SECONDS,
    model_timeout: float = DEFAULT_MODEL_TIMEOUT,
    clarify_timeout: float = conversations.DEFAULT_CLARIFY_TIMEOUT,
    timezone: str = conversations.DEFAULT_TIMEZONE,
    clock: Callable[[], date] | None = None,
    limits: Limits | None = None,
) -> FastAPI:
    if len(session_key) != 32 or session_key == message_key:
        raise ValueError("Cần bí mật phiên riêng dài 32 byte.")
    if concurrency < 1 or queue_size < 0 or not 0 < queue_timeout < float("inf"):
        raise ValueError("Cấu hình hàng đợi không hợp lệ.")
    if event_ttl <= 0:
        raise ValueError("Thời gian giữ sự kiện phải lớn hơn 0.")
    if heartbeat_seconds <= 0:
        raise ValueError("Chu kỳ heartbeat phải lớn hơn 0.")
    if model_timeout <= 0:
        raise ValueError("Thời gian chờ mô hình phải lớn hơn 0.")
    if not 0 < clarify_timeout < float("inf"):
        raise ValueError("Thời gian chờ làm rõ không hợp lệ.")
    tz = ZoneInfo(timezone)

    def warm_reads(
        pool: identity.Pool,
        drivers: Mapping[str, Driver],
        target: str = "",
        release: str = "",
    ) -> None:
        try:
            startup = not target
            if startup:
                with pool.connection() as db:
                    row = registry.pin(db)
                if not row:
                    return
                target, release = row["target"], str(row["release_id"])
            if driver := drivers.get(target):
                prepare_reads(driver, release, date.today().isoformat())
                if startup:
                    explore.prepare(driver, release)
        except Exception:  # noqa: BLE001 - optional planning must never take down the API.
            logger.warning("Could not prepare graph queries")

    async def reconcile_graphs(pool: identity.Pool) -> None:
        # Covers worker failures and readers interrupted by an API restart.
        while True:
            await run_in_threadpool(releases.stop_idle, pool, str(uuid4()))
            await asyncio.sleep(30)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        with ConnectionPool[identity.DB](
            dsn, min_size=1, max_size=6, kwargs={"row_factory": dict_row}, open=False
        ) as pool:
            # One API worker owns all live tasks. Reconcile before accepting requests.
            with pool.connection() as db:
                db.execute("UPDATE app.runs SET draining=false WHERE draining")
                db.execute("""UPDATE app.runs SET execution='interrupted',
                               duration_ms=EXTRACT(EPOCH FROM clock_timestamp()-started_at)*1000
                               WHERE execution='running'""")
            app.state.pool = pool
            with ExitStack() as owned_graphs:
                resolved_graphs: Mapping[str, Driver]
                if graphs is not None:
                    resolved_graphs = graphs
                else:
                    configured: dict[str, Driver] = {}
                    for color in ("blue", "green"):
                        uri = os.environ.get(f"CTU_{color.upper()}_URI")
                        cred = credentials(color)
                        if uri and cred:
                            configured[f"neo4j-{color}"] = owned_graphs.enter_context(
                                GraphDatabase.driver(
                                    uri, auth=("neo4j", cred), max_transaction_retry_time=0
                                )
                            )
                    resolved_graphs = configured
                app.state.browse = partial(explore.browse, resolved_graphs)
                app.state.graph_schema = {
                    "nodes": schema.NODES,
                    "links": list(schema.LINKS),
                    "paths": schema.PATHS,
                    "version": schema.SCHEMA["schema_version"],
                }
                app.state.warm_reads = partial(warm_reads, pool, resolved_graphs)
                async with (
                    memory.open_checkpointer(dsn, message_key=message_key) as checkpointer,
                    asyncio.TaskGroup() as tasks,
                ):

                    def make_runtime(
                        chat: ChatModelPort | None, port: EmbeddingPort | None
                    ) -> Runtime:
                        return Runtime(
                            chat,
                            embeddings=port,
                            graphs=resolved_graphs,
                            reranker=reranker,
                            retrieval_config=retrieval_config,
                            budget_config=budget_config,
                            model_timeout=model_timeout,
                            checkpointer=checkpointer,
                            read_originals=partial(conversations.read_originals, pool, source_root)
                            if source_root
                            else None,
                            memories=app.state.memories
                            if automatic_memory and getattr(chat, "is_local", False) is True
                            else None,
                            read_turn=lambda run, prior: conversations.read_turn(
                                pool,
                                app.state.cipher,
                                run,
                                prior,
                                include_units=isinstance(chat, ToolModel),
                            ),
                        )

                    app.state.model_cipher = model_cipher
                    app.state.make_runtime = make_runtime
                    chat, port = model, embeddings
                    if model_cipher:
                        with pool.connection() as db:
                            config, _ = model_config.current(db, model_cipher, "chat")
                            chat = endpoints.Chat("LLM", config) if config.base_url else None
                            vector, _ = model_config.current(db, model_cipher, "embedding")
                            port = endpoints.Embeddings(vector) if vector.base_url else None
                    app.state.memories = long_term.Memories(
                        pool, app.state.cipher, chat, model_timeout, memory_journal
                    )
                    app.state.runs = conversations.Runs(
                        pool,
                        app.state.cipher,
                        make_runtime(chat, port),
                        tasks,
                        event_ttl,
                        heartbeat_seconds,
                        concurrency,
                        queue_size,
                        queue_timeout,
                        clarify_timeout,
                    )
                    # Recover unexpired waiting clarifications BEFORE background cleanup or requests.
                    await app.state.runs.recover_waiting()
                    if resolved_graphs and os.getenv("CTU_GRAPH_ALWAYS_ON") == "1":
                        tasks.create_task(asyncio.to_thread(app.state.warm_reads))
                    cleanup = (
                        tasks.create_task(reconcile_graphs(pool))
                        if os.getenv("CTU_GRAPH_CONTROL")
                        and os.getenv("CTU_GRAPH_ALWAYS_ON") != "1"
                        else None
                    )
                    try:
                        yield
                    finally:
                        app.state.runs.close()
                        if cleanup:
                            cleanup.cancel()

    app = FastAPI(
        title="CTU AI Assistant",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        exception_handlers={HTTPException: problem, RequestValidationError: problem},
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[ANDROID_ORIGIN],
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=[
            "Authorization",
            "X-CTU-Client",
            "Idempotency-Key",
            "Last-Event-ID",
            "X-Operation",
            "X-Conversation-ID",
        ],
        expose_headers=["Retry-After", "X-Request-ID", "X-Next-Cursor"],
    )
    app.state.source_root = source_root
    app.state.limits = limits or Limits()
    app.state.session_key = session_key
    app.state.cipher = AESGCM(message_key)
    app.state.timezone = tz
    app.state.clock = clock

    @app.middleware("http")
    async def trace(request: Request, call_next: RequestResponseEndpoint) -> Response:
        request.state.request_id = str(uuid4())
        try:
            check_channel(request, origin)
            response = await call_next(request)
        except Exception as exc:  # noqa: BLE001 - do not serialize server exceptions or input
            response = await problem(request, exc)
        action = AUDITED.get(request.url.path) if request.method == "POST" else None
        if request.url.path.startswith(API_PREFIX + "/"):
            action = action or accounts.management_action(
                request, request.url.path.removeprefix(API_PREFIX)
            )
        if request.method == "POST" and (
            match := re.fullmatch(
                API_PREFIX + r"/releases/[^/]+/(approve|activate|rollback)", request.url.path
            )
        ):
            action = match[1] + "_release"
        path = request.url.path.removeprefix(API_PREFIX)
        if request.method == "POST" and re.fullmatch(r"/runs/[^/]+/feedback", path):
            action = "submit_feedback"
        elif request.method == "PATCH" and re.fullmatch(r"/feedback/[^/]+", path):
            action = "review_feedback"
        elif request.method == "DELETE" and re.fullmatch(r"/conversations/[^/]+", path):
            action = "delete_conversation"
        if action and response.status_code >= 400:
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
    responses: dict[int | str, dict[str, Any]] = {
        401: errors,
        403: errors,
        404: errors,
        409: errors,
        410: errors,
        422: errors,
        429: {**errors, "headers": {"Retry-After": {"schema": {"type": "integer"}}}},
        500: errors,
        503: errors,
    }
    for router in (
        identity.router,
        accounts.router,
        conversations.router,
        feedback.router,
        operations.router,
        model_settings.router,
        releases.router,
        knowledge.router,
    ):
        app.include_router(router, prefix=API_PREFIX, responses=responses)
    return app


def from_env(
    *,
    model: ChatModelPort | None = None,
    automatic_memory: bool = False,
    embeddings: EmbeddingPort | None = None,
    graphs: Mapping[str, Driver] | None = None,
) -> FastAPI:
    logging.getLogger("neo4j.notifications").setLevel(logging.ERROR)
    logger.addHandler(logging.StreamHandler())
    logger.setLevel(logging.INFO)
    password = Path("/run/secrets/api_password").read_text().strip()
    model_cipher = model_config.cipher() if model is None and embeddings is None else None
    return create_app(
        make_conninfo(host="postgres", dbname="ctu", user="ctu_api", password=password),
        source_root=Path("/var/lib/ctu-files"),
        model_cipher=model_cipher,
        model=model if model_cipher else model or endpoints.chat(),
        automatic_memory=automatic_memory,
        embeddings=embeddings if model_cipher else embeddings or endpoints.embeddings(),
        graphs=graphs,
        origin=os.environ["WEB_ORIGIN"],
        concurrency=int(os.environ.get("RUN_CONCURRENCY", "1")),
        queue_size=int(os.environ.get("RUN_QUEUE_SIZE", "4")),
        queue_timeout=float(os.environ.get("RUN_QUEUE_SECONDS", "30")),
        event_ttl=int(os.environ.get("SSE_KEEP_SECONDS", "30")),
        heartbeat_seconds=float(
            os.environ.get("SSE_HEARTBEAT_SECONDS", str(DEFAULT_HEARTBEAT_SECONDS))
        ),
        model_timeout=float(os.environ.get("MODEL_TIMEOUT_SECONDS", str(DEFAULT_MODEL_TIMEOUT))),
        clarify_timeout=float(
            os.environ.get("CLARIFY_TIMEOUT_SECONDS", str(conversations.DEFAULT_CLARIFY_TIMEOUT))
        ),
        timezone=os.environ.get("APP_TIMEZONE", conversations.DEFAULT_TIMEZONE),
        session_key=b64decode(Path("/run/secrets/session_key").read_text().strip(), validate=True),
        message_key=b64decode(Path("/run/secrets/message_key").read_text().strip(), validate=True),
        limits=Limits(
            **{
                name: int(os.environ[name.upper()])
                for name in Limits.model_fields
                if name.upper() in os.environ
            }
        ),
    )
