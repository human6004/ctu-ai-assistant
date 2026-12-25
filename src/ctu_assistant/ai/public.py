"""The in-process interface between conversations and the AI runtime."""

from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import date
from typing import Literal, Protocol
from uuid import UUID

from ctu_assistant.models import EmbeddingProfile

type Status = Literal["ANSWERED", "ABSTAINED", "UNAVAILABLE"]
type Stage = Literal["queued", "understanding", "generating", "verifying"]


@dataclass(frozen=True)
class UserContext:
    user_id: UUID
    org_id: str | None = None
    position: str | None = None
    # Unverified profile hint. Never use this UUID as a legal org_id.
    account_unit_id: UUID | None = None
    form_of_address: Literal["Anh/Chị", "Thầy/Cô", "Trung tính"] = "Anh/Chị"


@dataclass(frozen=True)
class GraphRelease:
    release_id: UUID
    target: str
    embedding: EmbeddingProfile


@dataclass(frozen=True)
class Run:
    request_id: str
    run_id: UUID
    conversation_id: UUID
    user_context: UserContext
    question: str
    as_of: date
    release: GraphRelease | None = None

    @property
    def thread_id(self) -> UUID:
        return self.conversation_id


@dataclass(frozen=True)
class Answer:
    text: str
    status: Status
    model_profile: str
    reason: str | None = None
    question_standalone: str | None = None


class Assistant(Protocol):
    def start_run(self, run: Run) -> AsyncIterator[Stage | Answer]: ...

    def cancel_run(self, run_id: UUID) -> None: ...
