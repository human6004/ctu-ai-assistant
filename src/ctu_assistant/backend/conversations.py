import asyncio
import json
import logging
from collections.abc import AsyncIterator
from dataclasses import replace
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
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from ctu_assistant import registry
from ctu_assistant.ai import public
from ctu_assistant.models import EmbeddingProfile

from . import identity
from .events import (
    DEFAULT_HEARTBEAT_SECONDS,
    Cancelled,
    Citations,
    Completed,
    Delta,
    Failure,
    Started,
    Stream,
    StreamEvent,
)
from .limits import check_ip
from .releases import stop_idle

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
    claims: list[public.Claim] = Field(default_factory=list)
    citations: list[public.Citation] = Field(default_factory=list)


class Outcome(BaseModel):
    execution: Literal["running", "completed", "failed", "cancelled", "interrupted"]
    status: public.Status | None
    abstain_reason: str | None
    model_profile: str | None
    as_of: date
    release_id: UUID | None
    policy_version: str | None = None


class Message(Content, Outcome):
    needs_review: bool = False
    message_id: UUID
    run_id: UUID
    role: Literal["user", "assistant"]
    created_at: datetime


class RunInfo(Outcome):
    queued: bool = False
    run_id: UUID
    request_id: UUID
    policy_action: public.PolicyAction | None = None
    trace: public.RunTrace | None = None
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


Key = Annotated[str, Header(min_length=1, max_length=128, pattern=r"^[!-~]+$")]


def lock_key(db: identity.DB, owner: UUID, key: bytes) -> None:
    # Serialize the two operations even when the conversation does not yet exist.
    lock = int.from_bytes(key[:8], signed=True) ^ int.from_bytes(owner.bytes[:8], signed=True)
    db.execute("SELECT pg_advisory_xact_lock(%s::bigint)", (lock,))


@router.post("/conversations", operation_id="createConversation", status_code=201)
def create(
    request: Request, user: Owner, body: NewConversation, idempotency_key: Key
) -> Conversation:
    pool: identity.Pool = request.app.state.pool
    key = identity.digest(idempotency_key)
    with pool.connection() as db:
        lock_key(db, user.id, key)
        if db.execute(
            """SELECT 1 FROM app.runs JOIN app.conversations USING (conversation_id)
               WHERE user_id=%s AND key_hash=%s""",
            (user.id, key),
        ).fetchone():
            raise HTTPException(409, "Khóa đã dùng để gửi câu hỏi.")
        row = db.execute(
            """INSERT INTO app.conversations (user_id, creation_hash, created_at, updated_at)
               VALUES (%s, %s, statement_timestamp(), statement_timestamp())
               ON CONFLICT (user_id, creation_hash) DO NOTHING
               RETURNING conversation_id, updated_at""",
            (user.id, key),
        ).fetchone()
        if not row:
            row = db.execute(
                """SELECT conversation_id, created_at AS updated_at FROM app.conversations
                   WHERE user_id=%s AND creation_hash=%s""",
                (user.id, key),
            ).fetchone()
        assert row
        identity.guard_write(db, user.id, user.login_session_id)
        return Conversation(**row)


class Unknown(BaseModel):
    status: Literal["unknown"] = "unknown"


class Recorded(BaseModel):
    status: Literal["recorded"] = "recorded"
    conversation_id: UUID
    run_id: UUID | None = None


@router.get(
    "/requests/reconcile", operation_id="reconcileRequest", response_model_exclude_none=True
)
def reconcile(
    request: Request,
    user: Owner,
    idempotency_key: Key,
    x_operation: Annotated[Literal["create_conversation", "send_message"], Header()],
    x_conversation_id: Annotated[UUID | None, Header()] = None,
) -> Recorded | Unknown:
    sending = x_operation == "send_message"
    if sending != (x_conversation_id is not None):
        raise HTTPException(422, "Mã hội thoại chỉ dùng khi đối soát câu hỏi.")
    key = identity.digest(idempotency_key)
    pool: identity.Pool = request.app.state.pool
    with pool.connection() as db:
        if sending:
            row = db.execute(
                """SELECT conversation_id, run_id FROM app.conversations
                   JOIN app.runs USING (conversation_id)
                   WHERE user_id=%s AND conversation_id=%s AND key_hash=%s""",
                (user.id, x_conversation_id, key),
            ).fetchone()
        else:
            row = db.execute(
                "SELECT conversation_id FROM app.conversations WHERE user_id=%s AND creation_hash=%s",
                (user.id, key),
            ).fetchone()
    return Recorded(**row) if row else Unknown()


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
                      abstain_reason, model_profile, as_of, release_id, policy_version,
                      role='assistant' AND EXISTS (
                          SELECT 1 FROM app.build_jobs j WHERE j.release_id=latest.release_id
                          AND j.staging @> '{"needs_review":true}'
                      ) AS needs_review
               FROM (SELECT m.message_id, m.run_id, m.role, m.content, m.created_at,
                            r.execution, r.status, r.abstain_reason, r.model_profile, r.as_of,
                            r.release_id, r.policy_version, r.started_at,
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


def record_question(
    pool: identity.Pool, cipher: AESGCM, run: public.Run, key: bytes, login_session_id: UUID
) -> public.Run:
    user, conversation_id, run_id = run.user_context, run.conversation_id, run.run_id
    with pool.connection() as db:
        if not db.execute(
            """SELECT 1 FROM app.conversations WHERE user_id=%s AND conversation_id=%s
               FOR UPDATE""",
            (user.user_id, conversation_id),
        ).fetchone():
            raise HTTPException(404, "Không tìm thấy hội thoại.")
        lock_key(db, user.user_id, key)
        if db.execute(
            "SELECT 1 FROM app.conversations WHERE user_id=%s AND creation_hash=%s",
            (user.user_id, key),
        ).fetchone():
            raise HTTPException(409, "Khóa đã dùng để tạo hội thoại.")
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
            identity.guard_write(db, user.user_id, login_session_id)
            return replace(run, run_id=previous["run_id"])
        try:
            graph = registry.pin(db)
            if graph:
                run = replace(
                    run,
                    release=public.GraphRelease(
                        graph["release_id"],
                        graph["target"],
                        EmbeddingProfile.model_validate(graph["embedding"]),
                    ),
                )
        except ValueError as exc:
            raise HTTPException(503, "Graph Release đang phục vụ không khả dụng.") from exc
        db.execute(
            """INSERT INTO app.runs (run_id, conversation_id, request_id, key_hash, as_of, release_id)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (
                run_id,
                conversation_id,
                run.request_id,
                key,
                run.as_of,
                run.release.release_id if run.release else None,
            ),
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
        identity.guard_write(db, user.user_id, login_session_id)
    return run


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
        concurrency: int = 1,
        queue_size: int = 4,
        queue_timeout: float = 30,
    ):
        self.pool = pool
        self.cipher = cipher
        self.ai = ai
        self.tasks = tasks
        self.event_ttl = event_ttl
        self.heartbeat_seconds = heartbeat_seconds
        self.streams: dict[UUID, Stream] = {}
        self.admissions: WeakValueDictionary[UUID, asyncio.Lock] = WeakValueDictionary()
        self.concurrency = concurrency
        self.queue_size = queue_size
        self.queue_timeout = queue_timeout
        self.active: dict[UUID, UUID] = {}
        self.waiting: dict[UUID, tuple[UUID, asyncio.Event, float]] = {}
        self.pending_failures: dict[UUID, tuple[UUID, float | None, float]] = {}

    async def submit(self, run: public.Run, key: bytes, login_session_id: UUID) -> UUID:
        start = perf_counter()
        admission = self.admissions.setdefault(run.conversation_id, asyncio.Lock())
        async with admission:
            # The receipt is visible to other requests as soon as PostgreSQL commits.
            stream = self.streams[run.run_id] = Stream(self.heartbeat_seconds)
            existing = None
            try:
                existing = await run_in_threadpool(
                    record_question, self.pool, self.cipher, run, key, login_session_id
                )
            finally:
                if existing is None or existing.run_id != run.run_id:
                    self.streams.pop(run.run_id, None)
            if existing.run_id != run.run_id:
                return existing.run_id
            stream.emit(
                Started(
                    run_id=run.run_id,
                    release_id=existing.release.release_id if existing.release else None,
                )
            )
            self.tasks.create_task(self.dispatch(existing, stream, start))
        return run.run_id

    def available(self, thread: UUID) -> bool:
        return len(self.active) < self.concurrency and thread not in self.active

    def release(self, thread: UUID) -> None:
        self.active.pop(thread)
        for run_id, (next_thread, ready, deadline) in self.waiting.items():
            if self.available(next_thread) and asyncio.get_running_loop().time() < deadline:
                self.waiting.pop(run_id)
                self.active[next_thread] = run_id
                ready.set()
                break

    def cancel(self, run_id: UUID) -> None:
        if stream := self.streams.get(run_id):
            stream.emit(Cancelled())
        if entry := self.waiting.pop(run_id, None):
            entry[1].set()
        self.ai.cancel_run(run_id)

    async def dispatch(self, run: public.Run, stream: Stream, start: float) -> None:
        try:
            await self.schedule(run, stream, start)
        finally:
            if run.release:
                await run_in_threadpool(
                    stop_idle, self.pool, run.request_id, run.release.release_id, run.run_id
                )

    async def schedule(self, run: public.Run, stream: Stream, start: float) -> None:
        if stream.closed:
            self.expire(run.run_id)
            return
        thread = run.thread_id
        deadline = None
        if self.available(thread):
            self.active[thread] = run.run_id
        elif len(self.waiting) >= self.queue_size:
            await self.produce(run, stream, start, "queue_full")
            return
        else:
            ready = asyncio.Event()
            deadline = asyncio.get_running_loop().time() + self.queue_timeout
            self.waiting[run.run_id] = (thread, ready, deadline)
            stream.progress("queued", start)
            try:
                async with asyncio.timeout_at(deadline):
                    await ready.wait()
            except TimeoutError:
                if self.waiting.pop(run.run_id, None):
                    await self.produce(run, stream, start, "queue_timeout")
                    return
            if self.active.get(thread) != run.run_id:
                self.expire(run.run_id)
                return
        try:
            # A cancellation may be committing while a predecessor releases the slot.
            async with stream.transition:
                expired = deadline is not None and asyncio.get_running_loop().time() >= deadline
            await self.produce(run, stream, start, "queue_timeout" if expired else None)
        finally:
            self.release(thread)

    def expire(self, run_id: UUID) -> None:
        asyncio.get_running_loop().call_later(self.event_ttl, self.streams.pop, run_id, None)

    def record_cancel(
        self, run_id: UUID, owner: identity.UserProfile, progress: float | None
    ) -> Started | None:
        with self.pool.connection() as db:
            result = db.execute(
                """UPDATE app.runs r SET execution='cancelled', first_progress_ms=%s,
                          draining=(r.release_id IS NOT NULL),
                          duration_ms=EXTRACT(EPOCH FROM clock_timestamp()-started_at)*1000
                   FROM app.conversations c WHERE r.conversation_id=c.conversation_id
                   AND r.run_id=%s AND c.user_id=%s AND r.execution='running'
                   RETURNING r.run_id, r.release_id""",
                (progress, run_id, owner.id),
            ).fetchone()
            identity.guard_write(db, owner.id, owner.login_session_id)
            return Started(**result) if result else None

    def save(
        self, run: public.Run, answer: public.Answer, progress: float | None, start: float
    ) -> None:
        user_id = run.user_context.user_id
        context = message_context(user_id, run.conversation_id, run.run_id, "assistant")
        content = Content(
            text=answer.text,
            question_standalone=answer.question_standalone,
            claims=list(answer.claims),
            citations=list(answer.citations),
        )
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
                          model_profile=%s, policy_version=%s, policy_action=%s, trace=%s,
                          first_progress_ms=%s, first_content_ms=%s, duration_ms=%s
                   FROM app.conversations c WHERE r.conversation_id=c.conversation_id
                   AND r.run_id=%s AND c.user_id=%s AND r.execution='running'""",
                (
                    answer.status,
                    answer.reason,
                    answer.model_profile,
                    answer.policy_version,
                    answer.policy_action,
                    Jsonb(answer.trace.model_dump()) if answer.trace is not None else None,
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
        self, run: public.Run, stream: Stream, start: float, busy: str | None = None
    ) -> None:
        try:
            answer = None
            if stream.closed:
                return
            if busy:
                address = run.user_context.form_of_address
                retry = "Vui lòng" if address == "Trung tính" else f"{address} vui lòng"
                answer = public.Answer(
                    f"Hệ thống đang bận. {retry} thử lại sau.",
                    "UNAVAILABLE",
                    "ctu-templates-v1",
                    busy,
                )
            else:
                async for event in self.ai.start_run(run):
                    if isinstance(event, public.Answer):
                        answer = event
                    else:
                        stream.progress(event, start)
            if answer is None or (not busy and stream.first_progress is None):
                raise ValueError("Thiếu kết quả.")
            await run_in_threadpool(self.save, run, answer, stream.first_progress, start)
            stream.emit(
                Delta(
                    text=answer.text,
                    segment_id="s1",
                    claim_ids=[c.claim_id for c in answer.claims],
                )
            )
            if answer.citations:
                stream.emit(Citations(as_of=run.as_of, citations=list(answer.citations)))
            stream.emit(Completed(status=answer.status, abstain_reason=answer.reason))
        except asyncio.CancelledError:
            if stream.closed:
                raise
            progress = stream.first_progress
            duration = (perf_counter() - start) * 1000
            self.pending_failures[run.run_id] = (run.user_context.user_id, progress, duration)
            stream.close()
            raise
        except Exception:  # noqa: BLE001 - contain producer failures without leaking a draft or breaking TaskGroup
            async with stream.transition:
                if stream.closed:
                    return
                progress = stream.first_progress
                duration = (perf_counter() - start) * 1000
                try:
                    await run_in_threadpool(self.mark_failed, run, start, progress)
                except Exception:  # noqa: BLE001 - never let mark_failed crash TaskGroup or other runs
                    self.pending_failures[run.run_id] = (
                        run.user_context.user_id,
                        progress,
                        duration,
                    )
                    logger.error(
                        json.dumps(
                            {"request_id": run.request_id, "event": "run_state_write_failed"}
                        )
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
            self.expire(run.run_id)


@router.post(
    "/conversations/{conversation_id}/messages", operation_id="sendMessage", status_code=202
)
async def send(
    request: Request,
    user: Owner,
    conversation_id: UUID,
    body: Question,
    idempotency_key: Key,
) -> Accepted:
    runs: Runs = request.app.state.runs
    timezone: ZoneInfo = request.app.state.timezone
    clock = getattr(request.app.state, "clock", None)
    question_date = clock() if clock is not None else datetime.now(timezone).date()
    as_of, submission_date, as_of_source = runs.ai.resolve_dates(
        body.question, question_date=question_date
    )
    run = public.Run(
        request.state.request_id,
        uuid4(),
        conversation_id,
        public.UserContext(
            user.id,
            position=user.position,
            account_unit_id=user.unit.id if user.unit else None,
            account_unit_name=user.unit.name if user.unit else None,
            form_of_address=user.form_of_address,
        ),
        body.question,
        as_of,
        submission_date=submission_date,
        as_of_source=as_of_source,
    )
    return Accepted(
        run_id=await runs.submit(run, identity.digest(idempotency_key), user.login_session_id)
    )


@router.get("/runs/{run_id}", operation_id="getRun")
def get_run(request: Request, user: Owner, run_id: UUID) -> RunInfo:
    pool: identity.Pool = request.app.state.pool
    runs: Runs = request.app.state.runs
    runs.reconcile_failed(user.id)
    with pool.connection() as db:
        row = db.execute(
            """SELECT r.run_id, r.request_id, r.execution, r.status, r.abstain_reason,
                      r.model_profile, r.as_of, r.release_id, r.policy_version,
                      r.policy_action, r.trace, r.first_progress_ms,
                      r.first_content_ms, r.duration_ms
               FROM app.runs r JOIN app.conversations c USING (conversation_id)
               WHERE c.user_id=%s AND r.run_id=%s""",
            (user.id, run_id),
        ).fetchone()
        if not row:
            raise HTTPException(404, "Không tìm thấy lượt hỏi.")
        return RunInfo(**row, queued=run_id in runs.waiting)


@router.post("/runs/{run_id}/cancel", operation_id="cancelRun")
async def cancel(request: Request, user: Owner, run_id: UUID) -> RunInfo:
    runs: Runs = request.app.state.runs
    stream = runs.streams.get(run_id)
    if stream:
        async with stream.transition:
            if not stream.closed:
                started = await run_in_threadpool(
                    runs.record_cancel, run_id, user, stream.first_progress
                )
                if started:
                    # Reconciliation may see the committed run before submit resumes.
                    if not stream.items:
                        stream.emit(started)
                    runs.cancel(run_id)
    return await run_in_threadpool(get_run, request, user, run_id)


def require_stream(
    request: Request,
    run: Annotated[RunInfo, Depends(get_run)],
    last_event_id: Annotated[str | None, Header()] = None,
) -> tuple[Stream, int]:
    runs: Runs = request.app.state.runs
    stream = runs.streams.get(run.run_id)
    raw = last_event_id or ""
    after_id = int(raw) if raw.isascii() and raw.isdigit() and len(raw) <= 9 else 0
    if stream is None or after_id > len(stream.items):
        raise HTTPException(410, "Không thể nối lại luồng. Vui lòng tải lại hội thoại.")
    return stream, after_id


@router.get(
    "/runs/{run_id}/events",
    response_class=EventSourceResponse,
    responses={200: {"model": StreamEvent}},
    operation_id="runEvents",
)
async def events(
    request: Request,
    user: Owner,
    subscription: Annotated[tuple[Stream, int], Depends(require_stream)],
) -> AsyncIterator[ServerSentEvent]:
    stream, after_id = subscription
    pool: identity.Pool = request.app.state.pool

    def active() -> bool:
        with pool.connection() as db:
            return identity.session_active(db, user.id, user.login_session_id)

    async for event in stream.subscribe(after_id):
        if not await run_in_threadpool(active):
            return
        yield event
