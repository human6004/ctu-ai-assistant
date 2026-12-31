"""Configured OpenAI-compatible endpoints. No redirects, environment proxies or failover."""

import asyncio
import json
import logging
import math
import os
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

import httpx

from .files import unique_fields
from .models import ChatMessage, EmbeddingProfile


class Endpoint:
    def __init__(self, prefix: str):
        self.url = os.environ.get(prefix + "_BASE_URL", "").rstrip("/")
        secret = Path("/run/secrets") / (prefix.lower() + "_api_key")
        self.key = (
            secret.read_text().strip()
            if secret.is_file()
            else os.getenv(prefix + "_API_KEY", "").strip()
        )
        access = os.getenv(prefix + "_ACCESS", "")
        self.trusted = access == "trusted@" + self.url
        self.public_release = (
            os.getenv("AI_PUBLIC_RELEASE") if access == "public-test@" + self.url else None
        )
        inputs = json.loads(os.getenv("AI_PUBLIC_INPUTS") or "[]") if self.public_release else []
        if not isinstance(inputs, list) or not all(isinstance(s, str) for s in inputs):
            raise ValueError("AI_PUBLIC_INPUTS phải là danh sách chuỗi JSON.")
        self.public_inputs = frozenset(inputs)
        self.model = os.getenv(prefix + "_MODEL", "")
        self.timeout = float(os.getenv("MODEL_TIMEOUT_SECONDS", "30"))
        parts = urlsplit(self.url)
        loopback = parts.hostname in {"localhost", "127.0.0.1", "::1", "host.docker.internal"}
        if (
            not parts.hostname
            or parts.username is not None
            or parts.query
            or parts.fragment
            or not 0 < self.timeout < float("inf")
            or (parts.scheme != "https" and not (parts.scheme == "http" and loopback))
            or not self.model.strip()
            or not self.key.isascii()
            or any(c.isspace() for c in self.key)
        ):
            raise ValueError(f"Cấu hình {prefix} không hợp lệ.")

    def allowed(self, release_id: UUID | None, *inputs: str) -> bool:
        return self.trusted or (
            bool(self.key)
            and release_id is not None
            and self.public_release == str(release_id)
            and all(text in self.public_inputs for text in inputs)
        )

    def post(self, path: str, **body: Any) -> dict[str, Any]:
        response = httpx.post(
            self.url + path,
            json={"model": self.model, **body},
            headers={"Authorization": f"Bearer {self.key}"} if self.key else {},
            trust_env=False,
            follow_redirects=False,
            timeout=self.timeout,
        )
        if not response.is_success:
            operation = (
                "json_schema"
                if "response_format" in body
                else "tools"
                if "tools" in body
                else "embeddings"
            )
            logging.getLogger("ctu.requests").warning(
                "Model request rejected: %s HTTP %d", operation, response.status_code
            )
            response.raise_for_status()
        result = json.loads(response.content, object_pairs_hook=unique_fields)
        if not isinstance(result, dict):
            raise TypeError("Invalid model response")
        return result


class Chat(Endpoint):
    @property
    def profile(self) -> str:
        return self.model

    async def complete(
        self, messages: list[dict[str, Any]], max_tokens: int, **options: Any
    ) -> dict[str, Any]:
        if effort := os.getenv("LLM_REASONING_EFFORT"):
            options["reasoning_effort"] = effort
        result = await asyncio.to_thread(
            self.post,
            "/chat/completions",
            messages=messages,
            temperature=0,
            max_tokens=max_tokens,
            **options,
        )
        message = result["choices"][0]["message"]
        if not isinstance(message, dict):
            raise TypeError("Invalid message")
        return message

    async def structured(
        self, task: str, messages: Sequence[ChatMessage], schema: dict[str, Any], *, max_tokens: int
    ) -> object:
        if task not in ("verifier", "document"):
            raise ValueError("Unsupported task")
        result = await self.complete(
            [m.model_dump() for m in messages],
            max_tokens,
            response_format={
                "type": "json_schema",
                "json_schema": {"name": task, "schema": schema, "strict": True},
            },
        )
        return result["content"]


class Embeddings(Endpoint):
    def __init__(self) -> None:
        super().__init__("EMBEDDING")
        self.profile = EmbeddingProfile(
            model_id=self.model,
            dimension=int(os.environ["EMBEDDING_DIMENSION"]),
            normalization="l2",
        )

    def embed(self, texts: list[str], *, release_id: UUID | None = None) -> list[list[float]]:
        if not self.allowed(release_id, *texts):
            raise ValueError("Embedding target or release not approved")
        result = self.post("/embeddings", input=texts)
        if result.get("model") != self.model or len(result["data"]) != len(texts):
            raise ValueError("Embedding profile mismatch")
        vectors = []
        for i, row in enumerate(result["data"]):
            values = row["embedding"]
            if (
                type(row["index"]) is not int
                or row["index"] != i
                or not isinstance(values, list)
                or len(values) != self.profile.dimension
                or not all(type(x) in (int, float) and math.isfinite(x) for x in values)
                or not (norm := math.hypot(*values))
                or not math.isfinite(norm)
            ):
                raise ValueError("Invalid embedding")
            vectors.append([x / norm for x in values])
        return vectors


def chat() -> Chat | None:
    return Chat("LLM") if os.getenv("LLM_BASE_URL") else None


def embeddings() -> Embeddings | None:
    return Embeddings() if os.getenv("EMBEDDING_BASE_URL") else None
