import json
from collections.abc import Callable, Sequence
from hashlib import sha256
from typing import Any

from ctu_assistant.models import ChatMessage, EmbeddingProfile


class Embeddings:
    def __init__(self, model: str = "local", dimension: int = 3, normalization: str = "none"):
        self.profile = EmbeddingProfile.model_validate(
            {
                "model_id": model,
                "dimension": dimension,
                "normalization": normalization,
            }
        )
        self.dimension = dimension
        self.texts: list[str] = []

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.texts.extend(texts)
        return [
            [float(byte) / 255 for byte in sha256(text.encode()).digest()[: self.dimension]]
            for text in texts
        ]


type StructuredHandler = Callable[[str, dict[str, Any]], object]


class ScriptedChatModel:
    """Controllable ChatModelPort fake recording calls and dispatching structured tasks."""

    profile = "trial-chat"

    def __init__(self, handler: StructuredHandler | None = None) -> None:
        self.generate_calls: list[str] = []
        self.structured_calls: list[tuple[str, dict[str, Any]]] = []
        self.forbid_calls = False
        self.max_tokens_seen: list[tuple[str, int]] = []
        self.handler = handler

    async def generate(self, question: str, *, max_tokens: int) -> str:
        if self.forbid_calls:
            raise AssertionError("ChatModelPort.generate must not be called")
        self.generate_calls.append(question)
        from ctu_assistant.ai.runtime import INTRO

        return INTRO

    async def structured(
        self,
        task: str,
        messages: Sequence[ChatMessage],
        schema: dict[str, Any],
        *,
        max_tokens: int,
    ) -> object:
        if self.forbid_calls:
            raise AssertionError(f"ChatModelPort.structured({task}) must not be called")
        assert messages[0].role == "system" and messages[1].role == "user"
        payload = json.loads(messages[1].content)
        self.structured_calls.append((task, payload))
        self.max_tokens_seen.append((task, max_tokens))
        if self.handler is None:
            raise AssertionError(f"Unexpected structured call: {task}")
        return self.handler(task, payload)
