"""Model capabilities shared by the application and Builder."""

from collections.abc import Sequence
from typing import Any, Literal, Protocol, runtime_checkable
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ChatMessage(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    role: Literal["system", "user", "assistant"]
    content: str


class StructuredModel(Protocol):
    """Automatic account memory also requires explicit application opt-in."""

    @property
    def profile(self) -> str: ...

    async def structured(
        self,
        task: str,
        messages: Sequence[ChatMessage],
        schema: dict[str, Any],
        *,
        max_tokens: int,
    ) -> object: ...


@runtime_checkable
class ToolModel(StructuredModel, Protocol):
    def allowed(self, release_id: UUID | None, *inputs: str) -> bool: ...

    async def complete(
        self, messages: list[dict[str, Any]], max_tokens: int, **options: Any
    ) -> dict[str, Any]: ...


class TextModel(StructuredModel, Protocol):
    async def generate(self, question: str, *, max_tokens: int) -> str: ...


type ChatModelPort = ToolModel | TextModel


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
