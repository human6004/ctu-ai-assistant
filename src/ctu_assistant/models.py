"""Model capabilities shared by the application and Builder."""

from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field


class ChatModelPort(Protocol):
    @property
    def profile(self) -> str: ...

    async def generate(self, question: str, *, max_tokens: int) -> str: ...


class EmbeddingProfile(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    model_id: str = Field(min_length=1)
    dimension: int = Field(gt=0, le=4096, strict=True)
    normalization: Literal["none", "l2"]


class EmbeddingPort(Protocol):
    @property
    def profile(self) -> EmbeddingProfile: ...

    def embed(self, texts: list[str]) -> list[list[float]]: ...
