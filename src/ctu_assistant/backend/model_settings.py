"""ADMIN edits are probed before publication. Never include a credential in a response."""

import asyncio
import json
import subprocess
from threading import Lock
from uuid import UUID

import httpx
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi import APIRouter, Depends, HTTPException, Request
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field, SecretStr

from ctu_assistant import endpoints
from ctu_assistant.model_config import PREFIX, Config, Options, Scope, current, grants, valid_url
from ctu_assistant.models import ChatMessage, EmbeddingProfile

from . import accounts, identity
from .identity import DB, Bearer, Pool
from .limits import check_ip

PATH = "/admin/models"
router = APIRouter(prefix=PATH, dependencies=[Depends(check_ip)])
publish = Lock()


class ModelEdit(Options):
    scope: Scope
    revision: int = Field(ge=0)
    api_key: SecretStr | None = Field(default=None, max_length=4096)
    copy_chat_revision: int | None = Field(default=None, ge=0)


class ModelStatus(Options):
    scope: Scope
    revision: int
    has_key: bool
    allowed: dict[str, str]
    ready: bool


class ModelSettings(BaseModel):
    enabled: bool
    items: list[ModelStatus]
    active_embedding: EmbeddingProfile | None


def status(db: DB, cipher: AESGCM | None) -> ModelSettings:
    items = []
    if cipher:
        for scope in ("chat", "document", "embedding", "ocr"):
            config, revision = current(db, cipher, scope)
            allowed = grants(PREFIX[scope]) if scope != "ocr" else {}
            ready = scope == "ocr"
            if config.base_url:
                if not valid_url(config.base_url):
                    raise HTTPException(503, "Kiểm tra URL trong cấu hình máy chủ.")
                port = endpoint(scope, config)
                ready = port.trusted or (
                    scope != "embedding"
                    and bool(port.public_release and port.key and port.public_inputs)
                )
            items.append(
                ModelStatus(
                    scope=scope,
                    revision=revision,
                    has_key=bool(config.key),
                    allowed=allowed,
                    ready=ready,
                    **config.model_dump(exclude={"key"}),
                )
            )
    row = db.execute("SELECT embedding FROM app.build_jobs WHERE state='Active'").fetchone()
    return ModelSettings(
        enabled=cipher is not None, items=items, active_embedding=row["embedding"] if row else None
    )


@router.get("", operation_id="getModelSettings")
def get_models(request: Request, credentials: Bearer) -> ModelSettings:
    pool: Pool = request.app.state.pool
    with pool.connection() as db:
        accounts.admin_profile(db, request, credentials)
        return status(db, request.app.state.model_cipher)


def endpoint(scope: Scope, config: Config) -> endpoints.Chat | endpoints.Embeddings:
    if scope == "embedding":
        return endpoints.Embeddings(config)
    return endpoints.Chat(PREFIX[scope], config)


def candidate(db: DB, cipher: AESGCM, body: ModelEdit) -> Config:
    old, revision = current(db, cipher, body.scope)
    if body.revision != revision:
        raise HTTPException(409, "Cấu hình đã thay đổi. Vui lòng tải lại.")
    if body.copy_chat_revision is not None:
        if body.scope != "document" or body.api_key is not None:
            raise HTTPException(422, "Chỉ có thể sao chép chatbot cho phân tích tài liệu.")
        chat, number = current(db, cipher, "chat")
        if number != body.copy_chat_revision:
            raise HTTPException(409, "Cấu hình chatbot đã thay đổi. Vui lòng tải lại.")
        return chat
    if body.scope == "ocr":
        if body.psm == 2 or body.api_key is not None or body.base_url or body.model_id:
            raise HTTPException(422, "Kiểm tra ngôn ngữ và chế độ phân vùng Tesseract.")
        return Config(language=body.language, psm=body.psm)
    url = body.base_url.strip().rstrip("/")
    if body.api_key is None and old.key and url != old.base_url:
        raise HTTPException(422, "Khi đổi URL, hãy nhập khóa mới hoặc chọn không dùng khóa.")
    return Config(
        base_url=url,
        model_id=body.model_id.strip(),
        key=old.key if body.api_key is None else body.api_key.get_secret_value().strip(),
        effort=body.effort if body.scope != "embedding" else "",
        dimension=body.dimension if body.scope == "embedding" else None,
    )


def probe(scope: Scope, config: Config) -> endpoints.Chat | endpoints.Embeddings | None:
    if scope == "ocr":
        languages = subprocess.run(
            ["tesseract", "--list-langs"], capture_output=True, timeout=5, check=True, text=True
        ).stdout.splitlines()
        if not set(config.language.split("+")).issubset(languages):
            raise HTTPException(422, "Tesseract chưa cài đủ ngôn ngữ đã chọn.")
        subprocess.run(
            [
                "tesseract",
                "stdin",
                "stdout",
                "-l",
                config.language,
                "--psm",
                str(config.psm),
                "tsv",
            ],
            input=b"P5\n100 100\n255\n" + b"\xff" * 10000,
            check=True,
            capture_output=True,
            timeout=10,
        )
        return None
    port = endpoint(scope, config)
    if not port.trusted:
        if isinstance(port, endpoints.Embeddings) or not (
            port.public_release and port.key and port.public_inputs
        ):
            raise HTTPException(
                422, "Đích chưa được cấp quyền gửi dữ liệu hoặc thiếu cấu hình thử công khai."
            )
        # Only inspect the catalogue. A synthetic prompt is outside the public input list.
        UUID(port.public_release)
        response = httpx.get(
            port.url + "/models",
            headers={"Authorization": f"Bearer {port.key}"},
            timeout=port.timeout,
            trust_env=False,
            follow_redirects=False,
        )
        response.raise_for_status()
        if not any(row["id"] == port.model for row in response.json()["data"]):
            raise HTTPException(422, "Không tìm thấy model trong danh mục máy chủ.")
    elif isinstance(port, endpoints.Embeddings):
        port.embed(["Kiểm tra kết nối"])
    else:
        if scope == "chat":
            tool = {"name": "check", "parameters": {"type": "object", "properties": {}}}
            message = asyncio.run(
                port.complete(
                    [{"role": "user", "content": "Call check with no arguments."}],
                    256,
                    tools=[{"type": "function", "function": tool}],
                    tool_choice="required",
                )
            )
            (call,) = message["tool_calls"]
            if (
                call["type"] != "function"
                or call["function"]["name"] != "check"
                or json.loads(call["function"]["arguments"]) != {}
            ):
                raise ValueError
        schema = {
            "type": "object",
            "properties": {"ok": {"type": "boolean"}},
            "required": ["ok"],
            "additionalProperties": False,
        }
        result = asyncio.run(
            port.structured(
                "document" if scope == "document" else "verifier",
                [ChatMessage(role="user", content="Return an object with ok set to true.")],
                schema,
                max_tokens=256,
            )
        )
        if not isinstance(result, str) or json.loads(result) != {"ok": True}:
            raise ValueError
    return port


def checked(
    request: Request, credentials: Bearer, body: ModelEdit
) -> tuple[identity.UserProfile, Config, endpoints.Chat | endpoints.Embeddings | None]:
    pool: Pool = request.app.state.pool
    cipher = request.app.state.model_cipher
    with pool.connection() as db:
        actor = accounts.admin_profile(db, request, credentials)
        if not cipher:
            raise HTTPException(409, "Máy chủ chưa bật chế độ AI.")
        config = candidate(db, cipher, body)
    try:
        return actor, config, probe(body.scope, config)
    except HTTPException:
        raise
    except Exception:  # noqa: BLE001 - provider errors can contain credentials
        raise HTTPException(
            422, "Kiểm tra thất bại. Xem lại kết nối và thông số đã nhập."
        ) from None


@router.post("/check", operation_id="checkModelSettings", status_code=204)
def check_models(request: Request, credentials: Bearer, body: ModelEdit) -> None:
    checked(request, credentials, body)


@router.post("", operation_id="applyModelSettings")
def apply_models(request: Request, credentials: Bearer, body: ModelEdit) -> ModelSettings:
    actor, config, port = checked(request, credentials, body)
    state = request.app.state
    pool: Pool = state.pool
    with publish:
        runtime = None
        with pool.connection() as db:
            if (
                identity.active_session_role(db, actor.id, actor.login_session_id, lock=True)
                != "ADMIN"
            ):
                raise HTTPException(401, "Phiên đăng nhập đã thay đổi.")
            if candidate(db, state.model_cipher, body) != config:
                raise HTTPException(409, "Cấu hình đã thay đổi. Vui lòng tải lại.")
            if isinstance(port, endpoints.Embeddings):
                db.execute("SELECT pg_advisory_xact_lock(709)")
                if db.execute("""SELECT 1 FROM app.build_jobs WHERE state IN
                    ('Draft','Validated','Planned','Writing','Readback')""").fetchone():
                    raise HTTPException(409, "Chờ dựng xong bản cập nhật trước khi đổi embedding.")
                db.execute(
                    "UPDATE app.build_settings SET embedding=%s",
                    (Jsonb(port.profile.model_dump()),),
                )
                runtime = state.make_runtime(state.runs.ai.model, port)
            elif body.scope == "chat":
                runtime = state.make_runtime(port, state.runs.ai.retriever.embeddings)
            db.execute(
                """INSERT INTO app.model_settings (scope,sealed) VALUES (%s,%s)
                ON CONFLICT(scope) DO UPDATE SET revision=app.model_settings.revision+1,
                sealed=excluded.sealed, changed_at=clock_timestamp()""",
                (body.scope, config.seal(state.model_cipher, body.scope)),
            )
            accounts.record(db, request, actor, "change_config", None)
            result = status(db, state.model_cipher)
            identity.guard_write(db, actor.id, actor.login_session_id)
        if runtime:
            state.runs.ai = runtime
        return result
