import asyncio
import json
import logging
from collections.abc import AsyncIterator
from datetime import date, datetime
from secrets import token_bytes
from time import perf_counter
from typing import Annotated, Literal
from uuid import UUID, uuid4
from weakref import WeakValueDictionary
from zoneinfo import ZoneInfo

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.sse import EventSourceResponse, ServerSentEvent
from psycopg import DatabaseError
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from ctu_assistant.ai import public

from . import identity
from .events import (
    DEFAULT_HEARTBEAT_SECONDS,
    Completed,
    Delta,
    Failure,
    Progress,
    Started,
    Stream,
    StreamEvent,
)
from .limits import check_ip

router = APIRouter(dependencies=[Depends(check_ip)])
logger = logging.getLogger("ctu.requests")
Owner = Annotated[identity.UserProfile, Depends(identity.require_consent)]
DEFAULT_TIMEZONE = "Asia/Ho_Chi_Minh"
# ponytail: fixed P1 cap; cursor pagination arrives in Ticket 22 (history & export).
CONVERSATIONS_LIMIT = 100
MESSAGES_LIMIT = 200


class NewConversation(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Conversation(BaseModel):
    conversation_id: UUID
    updated_at: datetime
    title: str | None = None


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=2000)


class Accepted(BaseModel):
    run_id: UUID


class Content(BaseModel):
    text: str
    question_standalone: str | None = None


class Outcome(BaseModel):
    execution: Literal["running", "completed", "failed"]
    status: public.Status | None
    abstain_reason: str | None
    model_profile: str | None
    as_of: date
    release_id: UUID | None


class Message(Content, Outcome):
    message_id: UUID
    run_id: UUID
    role: Literal["user", "assistant"]
    created_at: datetime


class RunInfo(Outcome):
    run_id: UUID
    request_id: UUID
    first_progress_ms: float | None
    first_content_ms: float | None
    duration_ms: float | None


def message_context(user_id: UUID, conversation_id: UUID, run_id: UUID, role: str) -> bytes:
    return f"{user_id}/{conversation_id}/{run_id}/{role}".encode()


def seal(cipher: AESGCM, context: bytes, content: Content) -> bytes:
    nonce = token_bytes(12)
    return nonce + cipher.encrypt(nonce, content.model_dump_json().encode(), context)


def read(cipher: AESGCM, context: bytes, content: bytes) -> Content:
    return Content.model_validate_json(cipher.decrypt(content[:12], content[12:], context))


@router.post("/conversations", operation_id="createConversation", status_code=201)
def create(request: Request, user: Owner, body: NewConversation) -> Conversation:
    pool: identity.Pool = request.app.state.pool
    with pool.connection() as db:
        row = db.execute(
            "INSERT INTO app.conversations (user_id) VALUES (%s) RETURNING conversation_id, updated_at",
            (user.id,),
        ).fetchone()
        assert row
        return Conversation(**row)


@router.get("/conversations", operation_id="listConversations")
def conversations(request: Request, user: Owner) -> list[Conversation]:
    pool: identity.Pool = request.app.state.pool
    with pool.connection() as db:
        rows = db.execute(
            """SELECT c.conversation_id, c.updated_at, first.run_id, first.content
               FROM app.conversations c LEFT JOIN LATERAL (
                  SELECT r.run_id, m.content FROM app.runs r JOIN app.messages m USING (run_id)
                  WHERE r.conversation_id=c.conversation_id AND m.role='user'
                  ORDER BY r.started_at, r.run_id LIMIT 1
               ) first ON true WHERE c.user_id=%s
               ORDER BY c.updated_at DESC, c.conversation_id LIMIT %s""",
            (user.id, CONVERSATIONS_LIMIT),
        )
        result = []
        for row in rows:
            title = None
            if row["content"]:
                context = message_context(user.id, row["conversation_id"], row["run_id"], "user")
                content = read(request.app.state.cipher, context, row["content"])
                title = " ".join(content.text.split())[:64]
            result.append(
                Conversation(
                    conversation_id=row["conversation_id"],
                    updated_at=row["updated_at"],
                    title=title,
                )
            )
        return result


def check_owner(db: identity.DB, user_id: UUID, conversation_id: UUID) -> None:
    if not db.execute(
        "SELECT 1 FROM app.conversations WHERE user_id=%s AND conversation_id=%s",
        (user_id, conversation_id),
    ).fetchone():
        raise HTTPException(404, "Không tìm thấy hội thoại.")


@router.get("/conversations/{conversation_id}/messages", operation_id="listMessages")
def history(request: Request, user: Owner, conversation_id: UUID) -> list[Message]:
    pool: identity.Pool = request.app.state.pool
    runs: Runs = request.app.state.runs
    runs.reconcile_failed(user.id)
    with pool.connection() as db:
        check_owner(db, user.id, conversation_id)
        rows = db.execute(
            """SELECT message_id, run_id, role, content, created_at, execution, status,
                      abstain_reason, model_profile, as_of, release_id
               FROM (SELECT m.message_id, m.run_id, m.role, m.content, m.created_at,
                            r.execution, r.status, r.abstain_reason, r.model_profile, r.as_of,
                            r.release_id, r.started_at,
                            CASE m.role WHEN 'user' THEN 0 ELSE 1 END AS turn_order
                     FROM app.messages m JOIN app.runs r USING (run_id)
                     JOIN app.conversations c USING (conversation_id)
                     WHERE c.user_id=%s AND c.conversation_id=%s
                     AND (m.role='user' OR r.execution='completed')
                     ORDER BY r.started_at DESC, r.run_id DESC, turn_order DESC
                     LIMIT %s) latest
               ORDER BY started_at, run_id, turn_order""",
            (user.id, conversation_id, MESSAGES_LIMIT),
        )
        messages = []
        for row in rows:
            context = message_context(user.id, conversation_id, row["run_id"], row["role"])
            content = read(request.app.state.cipher, context, row.pop("content"))
            messages.append(Message(**row, **content.model_dump()))
        return messages


def record_question(pool: identity.Pool, cipher: AESGCM, run: public.Run, key: bytes) -> UUID:
    user, conversation_id, run_id = run.user_context, run.conversation_id, run.run_id
    with pool.connection() as db:
        if not db.execute(
            """SELECT 1 FROM app.conversations WHERE user_id=%s AND conversation_id=%s
               FOR UPDATE""",
            (user.user_id, conversation_id),
        ).fetchone():
            raise HTTPException(404, "Không tìm thấy hội thoại.")
        previous = db.execute(
            """SELECT run_id, content FROM app.runs JOIN app.messages USING (run_id)
               JOIN app.conversations USING (conversation_id)
               WHERE user_id=%s AND conversation_id=%s AND key_hash=%s AND role='user'""",
            (user.user_id, conversation_id, key),
        ).fetchone()
        if previous:
            context = message_context(user.user_id, conversation_id, previous["run_id"], "user")
            if read(cipher, context, previous["content"]).text != run.question:
                raise HTTPException(409, "Khóa gửi đã dùng cho câu hỏi khác.")
            return UUID(str(previous["run_id"]))
        db.execute(
            """INSERT INTO app.runs (run_id, conversation_id, request_id, key_hash, as_of)
               VALUES (%s, %s, %s, %s, %s)""",
            (run_id, conversation_id, run.request_id, key, run.as_of),
        )
        context = message_context(user.user_id, conversation_id, run_id, "user")
        db.execute(
            "INSERT INTO app.messages (run_id, role, content) VALUES (%s, 'user', %s)",
            (run_id, seal(cipher, context, Content(text=run.question))),
        )
        db.execute(
            """UPDATE app.conversations SET updated_at=clock_timestamp()
               WHERE user_id=%s AND conversation_id=%s""",
            (user.user_id, conversation_id),
        )
    return run_id


class Runs:
    """One API process owns the producer. HTTP requests only observe its events."""

    def __init__(
        self,
        pool: identity.Pool,
        cipher: AESGCM,
        ai: public.Assistant,
        tasks: asyncio.TaskGroup,
        event_ttl: int,
        heartbeat_seconds: float = DEFAULT_HEARTBEAT_SECONDS,
    ):
        self.pool = pool
        self.cipher = cipher
        self.ai = ai
        self.tasks = tasks
        self.event_ttl = event_ttl
        self.heartbeat_seconds = heartbeat_seconds
        self.streams: dict[UUID, Stream] = {}
        self.admissions: WeakValueDictionary[UUID, asyncio.Lock] = WeakValueDictionary()
        self.threads: WeakValueDictionary[UUID, asyncio.Lock] = WeakValueDictionary()
        self.pending_failures: dict[UUID, tuple[UUID, float | None, float]] = {}

    async def submit(self, run: public.Run, key: bytes) -> UUID:
        start = perf_counter()
        admission = self.admissions.setdefault(run.conversation_id, asyncio.Lock())
        async with admission:
            existing = await run_in_threadpool(record_question, self.pool, self.cipher, run, key)
            if existing != run.run_id:
                return existing
            stream = self.streams[run.run_id] = Stream(self.heartbeat_seconds)
            stream.emit(Started(run_id=run.run_id))
            lock = self.threads.setdefault(run.thread_id, asyncio.Lock())
            self.tasks.create_task(self.produce(run, lock, stream, start))
        return run.run_id

    def save(self, run: public.Run, answer: public.Answer, progress: float, start: float) -> None:
        user_id = run.user_context.user_id
        context = message_context(user_id, run.conversation_id, run.run_id, "assistant")
        content = Content(text=answer.text, question_standalone=answer.question_standalone)
        with self.pool.connection() as db:
            inserted = db.execute(
                """INSERT INTO app.messages (run_id, role, content)
                   SELECT r.run_id, 'assistant', %s FROM app.runs r
                   JOIN app.conversations c USING (conversation_id)
                   WHERE r.run_id=%s AND c.user_id=%s AND r.execution='running'""",
                (seal(self.cipher, context, content), run.run_id, user_id),
            )
            if inserted.rowcount != 1:
                raise ValueError("Lượt hỏi không còn hiệu lực.")
            # Run deferred constraints inside the same transaction so commit-time checks
            # are measured without splitting persistence across two commits.
            db.execute("SET CONSTRAINTS ALL IMMEDIATE")
            first_content = (perf_counter() - start) * 1000
            finished = db.execute(
                """UPDATE app.runs r SET execution='completed', status=%s, abstain_reason=%s,
                          model_profile=%s, first_progress_ms=%s, first_content_ms=%s, duration_ms=%s
                   FROM app.conversations c WHERE r.conversation_id=c.conversation_id
                   AND r.run_id=%s AND c.user_id=%s AND r.execution='running'""",
                (
                    answer.status,
                    answer.reason,
                    answer.model_profile,
                    progress,
                    first_content,
                    (perf_counter() - start) * 1000,
                    run.run_id,
                    user_id,
                ),
            )
            if finished.rowcount != 1:
                raise ValueError("Không ghi được kết quả.")
            db.execute(
                """UPDATE app.conversations SET updated_at=clock_timestamp()
                   WHERE user_id=%s AND conversation_id=%s""",
                (user_id, run.conversation_id),
            )

    def _write_failed(
        self, db: identity.DB, run_id: UUID, user_id: UUID, progress: float | None, duration: float
    ) -> None:
        db.execute(
            """UPDATE app.runs r SET execution='failed', first_progress_ms=%s, duration_ms=%s
               FROM app.conversations c WHERE r.conversation_id=c.conversation_id
               AND r.run_id=%s AND c.user_id=%s AND r.execution='running'""",
            (progress, duration, run_id, user_id),
        )

    def mark_failed(self, run: public.Run, start: float, progress: float | None) -> None:
        duration = (perf_counter() - start) * 1000
        with self.pool.connection() as db:
            self._write_failed(db, run.run_id, run.user_context.user_id, progress, duration)

    def reconcile_failed(self, user_id: UUID) -> None:
        """Own transaction per run: a later error in the caller cannot roll the mark back."""
        for run_id, (owner, progress, duration) in list(self.pending_failures.items()):
            if owner != user_id:
                continue
            try:
                with self.pool.connection() as db:
                    self._write_failed(db, run_id, user_id, progress, duration)
            except DatabaseError:
                return  # Keep it pending; the owner's next read retries.
            self.pending_failures.pop(run_id, None)

    async def produce(
        self, run: public.Run, lock: asyncio.Lock, stream: Stream, start: float
    ) -> None:
        progress: float | None = None
        try:
            async with lock:
                answer = None
                async for event in self.ai.start_run(run):
                    if isinstance(event, public.Answer):
                        answer = event
                    else:
                        stream.emit(Progress(stage=event))
                        if progress is None:
                            progress = (perf_counter() - start) * 1000
                if answer is None or progress is None:
                    raise ValueError("Thiếu kết quả.")
                await run_in_threadpool(self.save, run, answer, progress, start)
                stream.emit(Delta(text=answer.text, segment_id="s1", claim_ids=[]))
                stream.emit(Completed(status=answer.status, abstain_reason=answer.reason))
        except asyncio.CancelledError:
            duration = (perf_counter() - start) * 1000
            self.pending_failures[run.run_id] = (run.user_context.user_id, progress, duration)
            stream.close()
            raise
        except Exception:  # noqa: BLE001 - contain producer failures without leaking a draft or breaking TaskGroup
            duration = (perf_counter() - start) * 1000
            try:
                await run_in_threadpool(self.mark_failed, run, start, progress)
            except Exception:  # noqa: BLE001 - never let mark_failed crash TaskGroup or other runs
                self.pending_failures[run.run_id] = (run.user_context.user_id, progress, duration)
                logger.error(
                    json.dumps({"request_id": run.request_id, "event": "run_state_write_failed"})
                )
            stream.emit(
                Failure(
                    title="Internal Server Error",
                    status=500,
                    detail="Không thể hoàn tất lượt hỏi.",
                    request_id=run.request_id,
                )
            )
        finally:
            stream.close()
            asyncio.get_running_loop().call_later(
                self.event_ttl, self.streams.pop, run.run_id, None
            )


@router.post(
    "/conversations/{conversation_id}/messages", operation_id="sendMessage", status_code=202
)
async def send(
    request: Request,
    user: Owner,
    conversation_id: UUID,
    body: Question,
    idempotency_key: Annotated[str, Header(min_length=1, max_length=128, pattern=r"^[!-~]+$")],
) -> Accepted:
    runs: Runs = request.app.state.runs
    timezone: ZoneInfo = request.app.state.timezone
    run = public.Run(
        request.state.request_id,
        uuid4(),
        conversation_id,
        public.UserContext(user.id),
        body.question,
        datetime.now(timezone).date(),
    )
    return Accepted(run_id=await runs.submit(run, identity.digest(idempotency_key)))


@router.get("/runs/{run_id}", operation_id="getRun")
def get_run(request: Request, user: Owner, run_id: UUID) -> RunInfo:
    pool: identity.Pool = request.app.state.pool
    runs: Runs = request.app.state.runs
    runs.reconcile_failed(user.id)
    with pool.connection() as db:
        row = db.execute(
            """SELECT r.run_id, r.request_id, r.execution, r.status, r.abstain_reason,
                      r.model_profile, r.as_of, r.release_id, r.first_progress_ms,
                      r.first_content_ms, r.duration_ms
               FROM app.runs r JOIN app.conversations c USING (conversation_id)
               WHERE c.user_id=%s AND r.run_id=%s""",
            (user.id, run_id),
        ).fetchone()
        if not row:
            raise HTTPException(404, "Không tìm thấy lượt hỏi.")
        return RunInfo(**row)


def require_stream(request: Request, run: Annotated[RunInfo, Depends(get_run)]) -> Stream:
    runs: Runs = request.app.state.runs
    stream = runs.streams.get(run.run_id)
    if stream is None:
        raise HTTPException(410, "Luồng đã đóng. Vui lòng tải lại hội thoại.")
    return stream


@router.get(
    "/runs/{run_id}/events",
    response_class=EventSourceResponse,
    responses={200: {"model": StreamEvent}},
    operation_id="runEvents",
)
async def events(
    stream: Annotated[Stream, Depends(require_stream)],
    last_event_id: Annotated[str | None, Header()] = None,
) -> AsyncIterator[ServerSentEvent]:
    # Unusable IDs (non-ASCII digits, oversized) replay the whole run instead of failing.
    raw = last_event_id or ""
    after_id = int(raw) if raw.isascii() and raw.isdigit() and len(raw) <= 9 else 0
    async for event in stream.subscribe(after_id):
        yield event
