"""Model capabilities shared by the application and Builder."""

from collections.abc import Sequence
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field


class ChatMessage(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    role: Literal["system", "user", "assistant"]
    content: str


class ChatModelPort(Protocol):
    """Only trusted adapters explicitly declaring is_local=True can process personal memory."""

    @property
    def profile(self) -> str: ...

    async def generate(self, question: str, *, max_tokens: int) -> str: ...

    async def structured(
        self,
        task: str,
        messages: Sequence[ChatMessage],
        schema: dict[str, Any],
        *,
        max_tokens: int,
    ) -> object: ...


class EmbeddingProfile(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    model_id: str = Field(min_length=1)
    dimension: int = Field(gt=0, le=4096, strict=True)
    normalization: Literal["none", "l2"]


class EmbeddingPort(Protocol):
    @property
    def profile(self) -> EmbeddingProfile: ...

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class RerankerPort(Protocol):
    """Optional EXPERIMENTAL cross-encoder port; disabled or failing keeps RRF order."""

    @property
    def profile(self) -> str: ...

    def rerank(self, query: str, documents: Sequence[str]) -> list[float]: ...
