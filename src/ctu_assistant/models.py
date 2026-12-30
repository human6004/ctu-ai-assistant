"""Only the generation capability needed by the first Q&A flow."""

from typing import Protocol


class ChatModelPort(Protocol):
    @property
    def profile(self) -> str: ...

    async def generate(self, question: str, *, max_tokens: int) -> str: ...
