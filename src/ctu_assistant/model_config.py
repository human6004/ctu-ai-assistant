"""One authenticated snapshot per model. Deployment still owns the data grants."""

import os
from base64 import b64decode
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from psycopg import Connection
from psycopg.rows import DictRow
from pydantic import BaseModel, ConfigDict, Field

type Scope = Literal["chat", "document", "embedding", "ocr"]
PREFIX = {"chat": "LLM", "document": "DOCUMENT_LLM", "embedding": "EMBEDDING"}


def cipher() -> AESGCM | None:
    path = Path("/run/secrets/model_key")
    if not path.is_file() and os.getenv("CTU_GRAPH_ALWAYS_ON") != "1":
        return None
    return AESGCM(b64decode(path.read_bytes().strip(), validate=True))


def valid_url(url: str) -> bool:
    try:
        parts = urlsplit(url)
        loopback = parts.hostname in {"localhost", "127.0.0.1", "::1", "host.docker.internal"}
        return (
            bool(parts.hostname)
            and parts.port != 0
            and parts.username is None
            and not any(c in url for c in "?#\\")
            and all(c.isprintable() and not c.isspace() for c in url)
            and (parts.scheme == "https" or (parts.scheme == "http" and loopback))
        )
    except ValueError:
        return False


def grants(prefix: str) -> dict[str, str]:
    allowed = {}
    for item in os.getenv(prefix + "_ACCESS", "").split():
        access, _, url = item.partition("@")
        if access in ("trusted", "public-test") and valid_url(url):
            if url in allowed:
                raise ValueError("Quyền gửi dữ liệu bị trùng.")
            allowed[url] = access
    return allowed


class Options(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True, hide_input_in_errors=True)
    base_url: str = Field(default="", max_length=1024)
    model_id: str = Field(default="", max_length=256)
    effort: str = Field(default="", pattern="^[a-zA-Z0-9_-]{0,32}$")
    dimension: int | None = Field(default=None, gt=0, le=4096)
    language: str = Field(default="vie", pattern=r"^[a-zA-Z_]{2,24}(\+[a-zA-Z_]{2,24}){0,4}$")
    psm: int = Field(default=6, ge=1, le=13)


class Config(Options):
    key: str = Field(default="", repr=False, max_length=4096)

    def seal(self, key: AESGCM, scope: Scope) -> bytes:
        nonce = os.urandom(12)
        return nonce + key.encrypt(nonce, self.model_dump_json().encode(), scope.encode())


def environment(prefix: str) -> Config:
    if prefix == "OCR":
        return Config(language=os.getenv("OCR_LANGUAGE", "vie"), psm=int(os.getenv("OCR_PSM", "6")))
    secret = Path("/run/secrets") / (prefix.lower() + "_api_key")
    return Config(
        base_url=os.getenv(prefix + "_BASE_URL", "").rstrip("/"),
        model_id=os.getenv(prefix + "_MODEL", ""),
        key=(
            secret.read_text() if secret.is_file() else os.getenv(prefix + "_API_KEY", "")
        ).strip(),
        effort=os.getenv(prefix + "_REASONING_EFFORT", ""),
        dimension=int(os.environ["EMBEDDING_DIMENSION"])
        if prefix == "EMBEDDING" and os.getenv("EMBEDDING_DIMENSION")
        else None,
    )


def current(
    db: Connection[DictRow], key: AESGCM, scope: Scope, *, worker: bool = False
) -> tuple[Config, int]:
    row = db.execute(
        "SELECT sealed FROM app.worker_models WHERE scope=%s"
        if worker
        else "SELECT sealed, revision FROM app.model_settings WHERE scope=%s",
        (scope,),
    ).fetchone()
    if not row:
        return environment(PREFIX.get(scope, "OCR")), 0
    sealed = row["sealed"]
    data = key.decrypt(sealed[:12], sealed[12:], scope.encode())
    return Config.model_validate_json(data), row.get("revision", 0)
