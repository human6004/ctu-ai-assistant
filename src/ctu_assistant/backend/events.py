"""Short-lived event history for the initial authenticated SSE connection."""

import asyncio
from collections.abc import AsyncIterator
from datetime import date
from time import perf_counter
from typing import Literal
from uuid import UUID

from fastapi.sse import ServerSentEvent
from pydantic import BaseModel

from ctu_assistant.ai.public import Citation, Stage, Status


class Problem(BaseModel):
    type: str = "about:blank"
    title: str
    status: int
    detail: str
    request_id: str


class Started(BaseModel):
    event: Literal["run.started"] = "run.started"
    run_id: UUID
    release_id: UUID | None = None


class Progress(BaseModel):
    event: Literal["progress"] = "progress"
    stage: Stage


class Delta(BaseModel):
    event: Literal["answer.delta"] = "answer.delta"
    text: str
    segment_id: str
    claim_ids: list[str]


class Citations(BaseModel):
    event: Literal["citations"] = "citations"
    as_of: date
    citations: list[Citation]


class Completed(BaseModel):
    event: Literal["run.completed"] = "run.completed"
    status: Status
    abstain_reason: str | None


class Cancelled(BaseModel):
    event: Literal["run.cancelled"] = "run.cancelled"


class Failure(Problem):
    event: Literal["error"] = "error"


class Heartbeat(BaseModel):
    event: Literal["heartbeat"] = "heartbeat"


type StreamEvent = (
    Started | Progress | Delta | Citations | Completed | Cancelled | Failure | Heartbeat
)
DEFAULT_HEARTBEAT_SECONDS = 5.0


TERMINAL = ("run.completed", "run.cancelled", "error")


class Stream:
    def __init__(self, heartbeat_seconds: float = DEFAULT_HEARTBEAT_SECONDS) -> None:
        if heartbeat_seconds <= 0:
            raise ValueError("Chu kỳ heartbeat phải lớn hơn 0.")
        self.heartbeat_seconds = heartbeat_seconds
        self.items: list[ServerSentEvent] = []
        self.ready = asyncio.Event()
        self.transition = asyncio.Lock()
        self.first_progress: float | None = None
        self.closed = False

    def progress(self, stage: Stage, start: float) -> None:
        if self.first_progress is None and not self.closed:
            self.first_progress = (perf_counter() - start) * 1000
        self.emit(Progress(stage=stage))

    def emit(self, item: StreamEvent) -> None:
        if self.closed:
            return
        self.items.append(ServerSentEvent(id=str(len(self.items) + 1), event=item.event, data=item))
        if item.event in TERMINAL:
            self.closed = True
        self.ready.set()

    def close(self) -> None:
        self.closed = True
        self.ready.set()

    async def subscribe(self, after_id: int = 0) -> AsyncIterator[ServerSentEvent]:
        index = max(0, after_id)
        while True:
            if index < len(self.items):
                item = self.items[index]
                yield item
                if item.event in TERMINAL:
                    return
                index += 1
                continue
            if self.closed:
                return
            self.ready.clear()
            try:
                await asyncio.wait_for(self.ready.wait(), timeout=self.heartbeat_seconds)
            except TimeoutError:
                if not self.closed and index == len(self.items):
                    yield ServerSentEvent(event="heartbeat", data=Heartbeat())
