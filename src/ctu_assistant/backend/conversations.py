import asyncio
import json
import logging
import subprocess
from collections.abc import AsyncIterator
from dataclasses import replace
from datetime import date, datetime
from itertools import pairwise
from pathlib import Path
from secrets import token_bytes
from time import perf_counter
from typing import Annotated, Literal
from uuid import UUID, uuid4
from weakref import WeakValueDictionary
from zoneinfo import ZoneInfo

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from fastapi.sse import EventSourceResponse, ServerSentEvent
from psycopg import DatabaseError
from psycopg.rows import DictRow
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from ctu_assistant import audit, files, pdf, registry
from ctu_assistant.ai import public
from ctu_assistant.models import EmbeddingProfile

from . import identity
from .contacts import contact_guidance
from .events import (
    DEFAULT_HEARTBEAT_SECONDS,
    Cancelled,
    Citations,
    Clarify,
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
DEFAULT_CLARIFY_TIMEOUT = 300.0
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


ClarificationId = Annotated[str, Field(min_length=1, max_length=64, pattern=r"^[0-9]+$")]


class ClarificationReply(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    clarification_id: ClarificationId
    answer: str = Field(min_length=1, max_length=2000)


class Resumed(BaseModel):
    run_id: UUID
    last_event_id: int


class Content(BaseModel):
    text: str
    question_standalone: str | None = None
    claims: list[public.Claim] = Field(default_factory=list)
    citations: list[public.Citation] = Field(default_factory=list)
    contact_guidance: public.ContactGuidance | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    missing_facts: list[str] = Field(default_factory=list)
    clarify_options: list[str] = Field(default_factory=list)


class Outcome(BaseModel):
    execution: Literal[
        "running",
        "waiting_clarification",
        "completed",
        "failed",
        "cancelled",
        "interrupted",
        "expired",
    ]
    status: public.Status | None
    abstain_reason: str | None
    model_profile: str | None
    as_of: date
    release_id: UUID | None
    policy_version: str | None = None


FeedbackStatus = Literal["new", "processing", "resolved"]


class Message(Content, Outcome):
    feedback_status: FeedbackStatus | None = Field(default=None, exclude_if=lambda v: v is None)
    needs_review: bool = False
    release_changed: bool = False
    release_activated_at: datetime | None = None
    message_id: UUID
    run_id: UUID
    role: Literal["user", "assistant"]
    message_kind: Literal["question", "clarify", "clarification_reply", "answer"] = "question"
    clarification_id: str | None = None
    clarify_expires_at: datetime | None = None
    created_at: datetime


class RunInfo(Outcome):
    queued: bool = False
    run_id: UUID
    request_id: UUID
    policy_action: public.PolicyAction | None = None
    trace: public.RunTrace | None = None
    clarification_id: str | None = None
    clarify_expires_at: datetime | None = None
    last_event_id: int = 0
    first_progress_ms: float | None
    first_content_ms: float | None
    duration_ms: float | None


def title_context(user_id: UUID, conversation_id: UUID) -> bytes:
    return f"{user_id}/{conversation_id}/title".encode()


def next_turn(db: identity.DB, run_id: UUID) -> int:
    row = db.execute(
        "SELECT COALESCE(MAX(turn_seq), 0) + 1 AS next_seq FROM app.messages WHERE run_id=%s",
        (run_id,),
    ).fetchone()
    assert row
    return int(row["next_seq"])


def message_context(
    user_id: UUID,
    conversation_id: UUID,
    run_id: UUID,
    role: str,
    *,
    turn_seq: int = 1,
    message_kind: str = "question",
    clarification_id: str | None = None,
) -> bytes:
    if (message_kind == "question" and turn_seq == 1) or (
        message_kind == "answer" and turn_seq == 2
    ):
        return f"{user_id}/{conversation_id}/{run_id}/{role}".encode()
    return (
        f"{user_id}/{conversation_id}/{run_id}/{role}/{turn_seq}/{message_kind}/"
        f"{clarification_id or ''}"
    ).encode()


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


class RenameConversation(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=120)


@router.patch("/conversations/{conversation_id}", operation_id="renameConversation")
def rename(
    request: Request, user: Owner, conversation_id: UUID, body: RenameConversation
) -> Conversation:
    pool: identity.Pool = request.app.state.pool
    context = title_context(user.id, conversation_id)
    title = seal(request.app.state.cipher, context, Content(text=body.title))
    with pool.connection() as db:
        row = db.execute(
            """UPDATE app.conversations SET title=%s, updated_at=clock_timestamp()
               WHERE user_id=%s AND conversation_id=%s RETURNING conversation_id, updated_at""",
            (title, user.id, conversation_id),
        ).fetchone()
        if not row:
            raise HTTPException(404, "Không tìm thấy hội thoại.")
        identity.guard_write(db, user.id, user.login_session_id)
        return Conversation(**row, title=body.title)


@router.delete(
    "/conversations/{conversation_id}", operation_id="deleteConversation", status_code=204
)
async def delete_conversation(request: Request, user: Owner, conversation_id: UUID) -> None:
    runs: Runs = request.app.state.runs
    memories: public.PersonalMemory = request.app.state.memories
    request.state.target = conversation_id

    def erase() -> list[DictRow]:
        with runs.pool.connection() as db:
            if not db.execute(
                """SELECT 1 FROM app.conversations WHERE user_id=%s AND conversation_id=%s
                   FOR UPDATE""",
                (user.id, conversation_id),
            ).fetchone():
                raise HTTPException(404, "Không tìm thấy hội thoại.")
            rows = db.execute(
                """SELECT run_id, execution, draining, release_id FROM app.runs
                   WHERE conversation_id=%s""",
                (conversation_id,),
            ).fetchall()
            # A cancelled producer can still be flushing its last checkpoint.
            if conversation_id in runs.active or any(
                row["execution"] == "running" or row["draining"] for row in rows
            ):
                raise HTTPException(409, "Hãy dừng lượt đang xử lý và thử xóa lại sau.")
            audit.record(
                db,
                request.state.request_id,
                user.id,
                "delete_conversation",
                "success",
                target=conversation_id,
            )
            memories.delete_conversation(
                db,
                user.id,
                conversation_id,
                lambda: identity.guard_write(db, user.id, user.login_session_id),
            )
            return rows

    async with runs.admissions.setdefault(conversation_id, asyncio.Lock()):
        try:
            rows = await run_in_threadpool(erase)
        except OSError as exc:
            raise HTTPException(503, "Không thể ghi nhận yêu cầu xóa hội thoại.") from exc
        for row in rows:
            run_id = row["run_id"]
            runs.clear_expiry(run_id)
            runs.pending_failures.pop(run_id, None)
            if stream := runs.streams.pop(run_id, None):
                stream.close()
                stream.items.clear()
            if row["execution"] == "waiting_clarification" and row["release_id"]:
                await run_in_threadpool(
                    stop_idle, runs.pool, request.state.request_id, row["release_id"]
                )


class ConversationSearch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(max_length=2000)
    cursor: str | None = Field(default=None, max_length=80)
    limit: int = Field(default=CONVERSATIONS_LIMIT, ge=1, le=CONVERSATIONS_LIMIT, strict=True)


@router.post("/conversations/search", operation_id="searchConversations")
def search_conversations(
    request: Request, response: Response, user: Owner, body: ConversationSearch
) -> list[Conversation]:
    return conversation_page(request, response, user, body.cursor, body.limit, body.query)


@router.get("/conversations", operation_id="listConversations")
def conversations(
    request: Request,
    response: Response,
    user: Owner,
    cursor: Annotated[str | None, Query(max_length=80)] = None,
    limit: Annotated[int, Query(ge=1, le=CONVERSATIONS_LIMIT)] = CONVERSATIONS_LIMIT,
) -> list[Conversation]:
    return conversation_page(request, response, user, cursor, limit, "")


@router.get("/me/memories", operation_id="listMemories")
def list_memories(request: Request, response: Response, user: Owner) -> list[public.MemoryItem]:
    memories: public.PersonalMemory = request.app.state.memories
    response.headers["X-Automatic-Memory"] = "on" if request.app.state.runs.ai.memories else "off"
    items = memories.list_items(user.id)
    finish_history_read(request, user)
    return items


@router.delete("/me/memories/{id}", operation_id="deleteMemory", status_code=204)
def delete_memory(request: Request, user: Owner, id: UUID) -> Response:
    return erase_memories(request, user, id)


@router.delete("/me/memories", operation_id="deleteMemories", status_code=204)
def delete_memories(request: Request, user: Owner) -> Response:
    return erase_memories(request, user, None)


def erase_memories(request: Request, user: Owner, target: UUID | None) -> Response:
    memories: public.PersonalMemory = request.app.state.memories
    pool: identity.Pool = request.app.state.pool
    try:
        with pool.connection() as db:
            if not memories.delete(
                db,
                user.id,
                target,
                lambda: identity.guard_write(db, user.id, user.login_session_id),
            ):
                raise HTTPException(404, "Không tìm thấy mục ghi nhớ.")
    except OSError as exc:
        raise HTTPException(503, "Không thể ghi nhận yêu cầu xóa bộ nhớ.") from exc
    return Response(status_code=204)


def finish_history_read(
    request: Request, user: Owner, expired: list[tuple[UUID, UUID | None]] | None = None
) -> None:
    pool: identity.Pool = request.app.state.pool
    runs: Runs = request.app.state.runs
    for run_id, release_id in expired or ():
        runs.clear_expiry(run_id)
        if release_id:
            stop_idle(pool, request.state.request_id, release_id)
    # A slow read can outlive its session. Check outside the export's frozen snapshot.
    with pool.connection() as db:
        if not identity.session_active(db, user.id, user.login_session_id):
            raise HTTPException(401, "Phiên đăng nhập đã thay đổi.")


def conversation_page(
    request: Request, response: Response, user: Owner, cursor: str | None, limit: int, query: str
) -> list[Conversation]:
    pool: identity.Pool = request.app.state.pool
    with pool.connection() as db:
        items = read_conversations(db, request.app.state.cipher, user.id, cursor, limit, query)
    finish_history_read(request, user)
    if len(items) > limit:
        items.pop()
        # Freeze the sort key. Renaming the anchor between reads moves its updated_at.
        last = items[-1]
        response.headers["X-Next-Cursor"] = f"{last.conversation_id}~{last.updated_at.isoformat()}"
    return items


def read_conversations(
    db: identity.DB,
    cipher: AESGCM,
    owner: UUID,
    cursor: str | None,
    limit: int | None,
    query: str,
    selected: UUID | None = None,
) -> list[Conversation]:
    needle = " ".join(query.split()).casefold()
    before = None
    anchor = None
    if cursor is not None:
        try:
            key, stamp = cursor.split("~", 1)
            anchor = UUID(key)
            before = datetime.fromisoformat(stamp)
            if before.tzinfo is None:
                raise ValueError
        except ValueError:
            raise HTTPException(422, "Mốc phân trang không hợp lệ.") from None
        check_owner(db, owner, anchor)
    # Search encrypted titles in batches and stop at the first complete page.
    with db.cursor(name="history_search") if needle else db.cursor() as cursor_rows:
        rows = cursor_rows.execute(
            """SELECT c.conversation_id, c.updated_at, c.title, first.run_id, first.content
               FROM app.conversations c LEFT JOIN LATERAL (
                  SELECT r.run_id, m.content FROM app.runs r JOIN app.messages m USING (run_id)
                  WHERE r.conversation_id=c.conversation_id AND m.role='user'
                    AND m.message_kind='question'
                  ORDER BY r.started_at, r.run_id LIMIT 1
               ) first ON c.title IS NULL WHERE c.user_id=%s
               AND (%s::uuid IS NULL OR c.conversation_id=%s)
               AND (%s::uuid IS NULL OR c.updated_at < %s
                    OR (c.updated_at = %s AND c.conversation_id > %s))
               ORDER BY c.updated_at DESC, c.conversation_id LIMIT %s""",
            (
                owner,
                selected,
                selected,
                anchor,
                before,
                before,
                anchor,
                None if needle or limit is None else limit + 1,
            ),
        )
        result: list[Conversation] = []
        for row in rows:
            title = None
            if row["title"]:
                context = title_context(owner, row["conversation_id"])
                title = read(cipher, context, row["title"]).text
            elif row["content"]:
                context = message_context(owner, row["conversation_id"], row["run_id"], "user")
                content = read(cipher, context, row["content"])
                title = " ".join(content.text.split())[:64]
            if needle and needle not in " ".join((title or "Hội thoại trống").split()).casefold():
                continue
            result.append(
                Conversation(
                    conversation_id=row["conversation_id"],
                    updated_at=row["updated_at"],
                    title=title,
                )
            )
            if limit is not None and len(result) > limit:
                break
    return result


def check_owner(db: identity.DB, user_id: UUID, conversation_id: UUID) -> None:
    if not db.execute(
        "SELECT 1 FROM app.conversations WHERE user_id=%s AND conversation_id=%s",
        (user_id, conversation_id),
    ).fetchone():
        raise HTTPException(404, "Không tìm thấy hội thoại.")


@router.get("/conversations/{conversation_id}/messages", operation_id="listMessages")
def history(
    request: Request,
    response: Response,
    user: Owner,
    conversation_id: UUID,
    cursor: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=MESSAGES_LIMIT)] = MESSAGES_LIMIT,
) -> list[Message]:
    pool: identity.Pool = request.app.state.pool
    runs: Runs = request.app.state.runs
    runs.reconcile_failed(user.id)
    with pool.connection() as db:
        check_owner(db, user.id, conversation_id)
        anchor = None
        if cursor:
            anchor = db.execute(
                """SELECT started_at, run_id, turn_seq FROM app.messages
                   JOIN app.runs USING (run_id) JOIN app.conversations USING (conversation_id)
                   WHERE user_id=%s AND conversation_id=%s AND message_id=%s""",
                (user.id, conversation_id, cursor),
            ).fetchone()
            if not anchor:
                raise HTTPException(404, "Không tìm thấy tin nhắn.")
        expired = registry.expire_clarifications(db, conversation_id=conversation_id)
        messages = read_messages(
            db, request.app.state.cipher, user.id, conversation_id, anchor, limit + 1
        ).get(conversation_id, [])
        if len(messages) > limit:
            messages.pop(0)
            response.headers["X-Next-Cursor"] = str(messages[0].message_id)
    finish_history_read(request, user, expired)
    return messages


@router.get("/runs/{run_id}/sources/{fragment_id}", operation_id="readSource")
def read_source(request: Request, user: Owner, run_id: UUID, fragment_id: str) -> str:
    return checked_source(request, user, run_id, fragment_id)[1].quote


@router.get("/runs/{run_id}/sources/{fragment_id}/image", operation_id="sourceImage")
def source_image(request: Request, user: Owner, run_id: UUID, fragment_id: str) -> str | None:
    release, citation = checked_source(request, user, run_id, fragment_id)
    source = citation_image(request, user, release, citation)
    return source.image if source else None


class DocumentImage(BaseModel):
    image: str
    document_id: UUID
    revision: UUID


def citation_image(
    request: Request, user: Owner, release: UUID, citation: public.Citation
) -> DocumentImage | None:
    with request.app.state.pool.connection() as db:
        row = pdf_source(db, release, citation)
    if row is None:
        return None
    try:
        data = files.read(request.app.state.source_root, row["pdf_hash"])
    except (ValueError, OSError) as exc:
        raise HTTPException(503, "Không đối chiếu được bản gốc.") from exc
    try:
        image = pdf.parse(data, citation.source.page, row["bounds"])
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        raise HTTPException(503, "Không mở được bản gốc.") from exc
    finish_history_read(request, user)
    return DocumentImage(image=str(image), document_id=row["document_id"], revision=row["revision"])


def pdf_source(db: identity.DB, release: UUID, citation: public.Citation) -> DictRow | None:
    source = citation.source
    rows = db.execute(
        """
            SELECT r.document_id,r.id AS revision,d.pdf_hash,d.method,
                   coalesce(r.layout->'boxes',d.boxes)->((u.item->>'key')::int) AS bounds,
                   CASE WHEN coalesce(r.layout->'boxes',d.boxes) = d.boxes
                        THEN first.content->'units'->((u.item->>'key')::int) END AS original
            FROM app.build_jobs j JOIN app.snapshot_revisions sr USING(snapshot_id)
            JOIN app.approvals a ON a.revision=sr.revision
            JOIN app.revisions r ON r.id=a.revision JOIN app.documents d ON d.id=coalesce(r.source_id,r.document_id)
            JOIN LATERAL (SELECT content FROM app.revisions first
                WHERE first.document_id=r.document_id AND coalesce(first.source_id,first.document_id)=d.id
                ORDER BY first.sequence LIMIT 1) first ON true
            CROSS JOIN LATERAL jsonb_array_elements(a.record->'units') u(item)
            WHERE j.release_id=%s AND a.record->>'source_hash'=%s
              AND (u.item->>'page')::int=%s AND (u.item->>'offset')::int=%s
              AND u.item->>'text'=%s AND coalesce((
                  SELECT owner.record->>'number' FROM app.snapshot_revisions other
                  JOIN app.approvals owner ON owner.revision=other.revision
                  WHERE other.snapshot_id=j.snapshot_id
                    AND owner.record->>'key'=u.item->'amends'->>'document'
              ), a.record->>'number')=%s""",
        (
            release,
            source.sha256,
            source.page,
            source.offset,
            citation.quote,
            citation.document.number,
        ),
    ).fetchall()
    if not rows:
        return None
    if len(rows) != 1 or not rows[0]["bounds"]:
        raise HTTPException(409, "Không xác định được vị trí trên bản gốc.")
    return rows[0]


def read_originals(
    pool: identity.Pool, root: Path, release: UUID, citations: tuple[public.Citation, ...]
) -> dict[str, str]:
    originals: dict[str, str] = {}
    verified: set[str] = set()
    with pool.connection() as db:
        for citation in citations:
            try:
                row = pdf_source(db, release, citation)
                if (
                    not row
                    or row["method"] != "pdf"
                    or not row["original"]
                    or row["original"]["page"] != citation.source.page
                ):
                    continue
                # Revision 1 is the immutable extraction made before the first edit.
                if row["pdf_hash"] not in verified:
                    files.read(root, row["pdf_hash"])
                    verified.add(row["pdf_hash"])
                originals[citation.source.fragment_id] = row["original"]["text"]
            except (HTTPException, OSError, ValueError):
                continue
    return originals


def checked_source(
    request: Request, user: Owner, run_id: UUID, fragment_id: str
) -> tuple[UUID, public.Citation]:
    pool: identity.Pool = request.app.state.pool
    with pool.connection() as db:
        history_rows = read_messages(db, request.app.state.cipher, user.id, None, only_run=run_id)
    messages = next(iter(history_rows.values()), [])
    return verify_source(request, user, messages, fragment_id)


def verify_source(
    request: Request, user: Owner, messages: list[Message], fragment_id: str
) -> tuple[UUID, public.Citation]:
    for message in messages:
        if message.role != "assistant" or not message.release_id:
            continue
        for citation in message.citations:
            source = citation.source
            if source.fragment_id != fragment_id:
                continue
            try:
                root = request.app.state.source_root
                if not root or source.page < 1 or source.offset < 0 or source.length <= 0:
                    raise ValueError
                page = files.read(root, source.sha256).split(b"\f")[source.page - 1]
                raw = page[source.offset : source.offset + source.length]
                if len(raw) != source.length or raw != citation.quote.encode():
                    raise ValueError
            except (ValueError, IndexError, OSError) as exc:
                raise HTTPException(503, "Không đối chiếu được tệp nguồn.") from exc
            finish_history_read(request, user)
            return message.release_id, citation
    raise HTTPException(404, "Không tìm thấy trích dẫn.")


def read_messages(
    db: identity.DB,
    cipher: AESGCM,
    owner: UUID,
    conversation_id: UUID | None,
    anchor: DictRow | None = None,
    limit: int | None = None,
    *,
    only_run: UUID | None = None,
) -> dict[UUID, list[Message]]:
    rows = db.execute(
        """SELECT latest.*,
                  CASE WHEN latest.role='assistant' AND latest.message_kind='answer' THEN
                      (SELECT f.status FROM app.feedback f WHERE f.run_id=latest.run_id
                       ORDER BY f.created_at DESC, f.feedback_id DESC LIMIT 1)
                  END AS feedback_status,
                  role='assistant' AND coalesce(j.staging @> '{"needs_review":true}', false)
                      AS needs_review,
                  role='assistant' AND coalesce(latest.release_id <> s.active_release, false)
                      AS release_changed,
                  j.staging #>> '{history,0,at}' AS release_activated_at
           FROM (SELECT c.conversation_id, m.message_id, m.run_id, m.role, m.message_kind, m.clarification_id,
                        m.turn_seq, m.content, m.created_at, r.execution,
                        CASE WHEN m.message_kind='clarify' THEN 'CLARIFY'
                             ELSE r.status END AS status,
                        CASE WHEN m.message_kind='clarify' THEN 'missing_fact'
                             ELSE r.abstain_reason END AS abstain_reason,
                        r.model_profile, r.as_of, r.release_id, r.policy_version,
                        CASE WHEN m.message_kind='clarify'
                                  AND r.execution='waiting_clarification'
                                  AND r.clarify_event_id=m.clarification_id
                             THEN r.clarify_expires_at ELSE NULL END AS clarify_expires_at,
                        r.started_at
                 FROM app.messages m JOIN app.runs r USING (run_id)
                 JOIN app.conversations c USING (conversation_id)
                 WHERE c.user_id=%s AND (%s::uuid IS NULL OR c.conversation_id=%s)
                 AND (%s::uuid IS NULL OR r.run_id=%s)
                 AND (%s OR (r.started_at, r.run_id, m.turn_seq) < (%s,%s,%s))
                 AND (m.role='user' OR m.message_kind='clarify' OR r.execution='completed')
                 ORDER BY r.started_at DESC, r.run_id DESC, m.turn_seq DESC
                 LIMIT %s) latest
           LEFT JOIN app.build_jobs j ON j.release_id=latest.release_id
           LEFT JOIN app.build_settings s ON s.singleton
           ORDER BY started_at, run_id, turn_seq""",
        (
            owner,
            conversation_id,
            conversation_id,
            only_run,
            only_run,
            anchor is None,
            anchor and anchor["started_at"],
            anchor and anchor["run_id"],
            anchor and anchor["turn_seq"],
            limit,
        ),
    )
    messages: dict[UUID, list[Message]] = {}
    for row in rows:
        cid = row.pop("conversation_id")
        turn_seq = row.pop("turn_seq")
        context = message_context(
            owner,
            cid,
            row["run_id"],
            row["role"],
            turn_seq=turn_seq,
            message_kind=row["message_kind"],
            clarification_id=row["clarification_id"],
        )
        content = read(cipher, context, row.pop("content"))
        messages.setdefault(cid, []).append(Message(**row, **content.model_dump()))
    return messages


class ConversationExport(Conversation):
    messages: list[Message]


@router.get("/me/conversations/export", operation_id="exportConversations")
def export_conversations(
    request: Request, response: Response, user: Owner, conversation_id: UUID | None = None
) -> list[ConversationExport]:
    pool: identity.Pool = request.app.state.pool
    runs: Runs = request.app.state.runs
    runs.reconcile_failed(user.id)
    cipher = request.app.state.cipher
    with pool.connection() as db:
        expired = registry.expire_clarifications(
            db, conversation_id=conversation_id, user_id=user.id
        )
        db.commit()
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        items = read_conversations(db, cipher, user.id, None, None, "", conversation_id)
        if conversation_id and not items:
            raise HTTPException(404, "Không tìm thấy hội thoại.")
        messages = read_messages(db, cipher, user.id, conversation_id)
    finish_history_read(request, user, expired)
    response.headers["Content-Disposition"] = 'attachment; filename="conversations.json"'
    return [
        ConversationExport(**item.model_dump(), messages=messages.get(item.conversation_id, []))
        for item in items
    ]


def read_turn(
    pool: identity.Pool,
    cipher: AESGCM,
    run: public.Run,
    previous_id: UUID | None,
    *,
    include_units: bool = False,
) -> public.PreviousTurn | None:
    """Read the last completed turn after admission, or a deferred turn of this owner."""
    owner, cid = run.user_context.user_id, run.conversation_id
    with pool.connection() as db:
        row = db.execute(
            """SELECT r.run_id, r.trace->>'as_of_source' AS as_of_source
               FROM app.runs r JOIN app.conversations c USING (conversation_id)
               WHERE c.user_id=%s AND c.conversation_id=%s AND r.execution='completed'
                 AND COALESCE(r.abstain_reason,'') NOT IN ('queue_full','queue_timeout','clarification_pending')
                 AND (%s::uuid IS NULL OR r.run_id=%s)
               ORDER BY r.started_at DESC, r.run_id DESC LIMIT 1""",
            (owner, cid, previous_id, previous_id),
        ).fetchone()
        if not row:
            return None
        messages = read_messages(db, cipher, owner, cid, only_run=row["run_id"])[cid]
    turn = public.PreviousTurn(
        run_id=str(messages[0].run_id),
        message_id=str(messages[0].message_id),
        as_of=messages[0].as_of.isoformat(),
        as_of_source=row["as_of_source"],
        question=messages[0].text,
        replies=[
            (str(reply.message_id), reply.text, prompt.missing_facts)
            for prompt, reply in pairwise(messages)
            if reply.message_kind == "clarification_reply"
        ],
        documents=list(
            dict.fromkeys(c.document.number or c.document.title for c in messages[-1].citations)
        ),
    )
    if (
        include_units
        and run.release
        and str(messages[-1].release_id) == str(run.release.release_id)
    ):
        turn["source_units"] = [
            f"{c.document.number or c.document.title} · {c.unit_path}"
            for c in messages[-1].citations[:4]
        ]
    return turn


def record_question(
    pool: identity.Pool,
    cipher: AESGCM,
    run: public.Run,
    key: bytes,
    login_session_id: UUID,
) -> public.Run:
    user, conversation_id, run_id = run.user_context, run.conversation_id, run.run_id
    expired: list[tuple[UUID, UUID | None]] = []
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
               WHERE user_id=%s AND conversation_id=%s AND key_hash=%s
                 AND role='user' AND message_kind='question'""",
            (user.user_id, conversation_id, key),
        ).fetchone()
        if previous:
            context = message_context(user.user_id, conversation_id, previous["run_id"], "user")
            if read(cipher, context, previous["content"]).text != run.question:
                raise HTTPException(409, "Khóa gửi đã dùng cho câu hỏi khác.")
            identity.guard_write(db, user.user_id, login_session_id)
            return replace(run, run_id=previous["run_id"])
        expired = registry.expire_clarifications(db, conversation_id=conversation_id)
        if db.execute(
            """SELECT 1 FROM app.runs
               WHERE conversation_id=%s AND execution='waiting_clarification'""",
            (conversation_id,),
        ).fetchone():
            raise HTTPException(
                409,
                "Hội thoại đang có lượt chờ bổ sung dữ kiện. "
                "Vui lòng trả lời yêu cầu đang chờ hoặc dừng lượt cũ.",
            )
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
            """INSERT INTO app.messages (run_id, role, turn_seq, message_kind, content)
               VALUES (%s, 'user', 1, 'question', %s)""",
            (run_id, seal(cipher, context, Content(text=run.question))),
        )
        db.execute(
            """UPDATE app.conversations SET updated_at=clock_timestamp()
               WHERE user_id=%s AND conversation_id=%s""",
            (user.user_id, conversation_id),
        )
        identity.guard_write(db, user.user_id, login_session_id)
    for _, exp_rel in expired:
        if exp_rel is not None:
            stop_idle(pool, run.request_id, exp_rel)
    return run


def lock_owned_run(db: identity.DB, run_id: UUID, user_id: UUID) -> UUID:
    # Re-evaluate the deadline only after any competing command releases the row.
    row = db.execute(
        """SELECT r.conversation_id FROM app.runs r
           JOIN app.conversations c USING (conversation_id)
           WHERE r.run_id=%s AND c.user_id=%s FOR UPDATE OF c,r""",
        (run_id, user_id),
    ).fetchone()
    if not row:
        raise HTTPException(404, "Không tìm thấy lượt hỏi.")
    conversation_id: UUID = row["conversation_id"]
    return conversation_id


def record_clarification_reply(
    pool: identity.Pool,
    cipher: AESGCM,
    *,
    owner: identity.UserProfile,
    run_id: UUID,
    request_id: str,
    reply: ClarificationReply,
) -> tuple[public.Run, int, float]:
    with pool.connection() as db:
        conversation_id = lock_owned_run(db, run_id, owner.id)
        expired = registry.expire_clarifications(db, run_id=run_id)
        updated = db.execute(
            """UPDATE app.runs r
               SET execution='running',
                   status=NULL,
                   abstain_reason=NULL,
                   clarify_event_id=NULL,
                   clarify_expires_at=NULL
               FROM app.conversations c
               WHERE r.conversation_id=c.conversation_id
                 AND r.run_id=%s AND c.user_id=%s
                 AND r.execution='waiting_clarification'
                 AND r.clarify_event_id=%s
                 AND r.clarify_expires_at > clock_timestamp()
               RETURNING r.as_of, r.release_id, r.last_event_id,
                         EXTRACT(EPOCH FROM clock_timestamp()-r.started_at) AS elapsed""",
            (run_id, owner.id, reply.clarification_id),
        ).fetchone()
        if not updated:
            # Commit any lazy expiration before rejecting the stale or racing reply.
            db.commit()
            resumed_result = None
        else:
            start = perf_counter() - float(updated["elapsed"])
            release_obj: public.GraphRelease | None = None
            if updated["release_id"] is not None:
                graph = registry.pinned_release(db, updated["release_id"])
                if not graph:
                    raise HTTPException(
                        503, "Graph Release đã gắn với lượt chờ không còn khả dụng."
                    )
                release_obj = public.GraphRelease(
                    graph["release_id"],
                    graph["target"],
                    EmbeddingProfile.model_validate(graph["embedding"]),
                )
            original_row = db.execute(
                """SELECT content FROM app.messages
                   WHERE run_id=%s AND role='user' AND message_kind='question'""",
                (run_id,),
            ).fetchone()
            assert original_row
            question = read(
                cipher,
                message_context(owner.id, conversation_id, run_id, "user"),
                original_row["content"],
            ).text
            next_seq = next_turn(db, run_id)
            context = message_context(
                owner.id,
                conversation_id,
                run_id,
                "user",
                turn_seq=next_seq,
                message_kind="clarification_reply",
                clarification_id=reply.clarification_id,
            )
            db.execute(
                """INSERT INTO app.messages
                       (run_id, role, turn_seq, message_kind, clarification_id, content)
                   VALUES (%s, 'user', %s, 'clarification_reply', %s, %s)""",
                (
                    run_id,
                    next_seq,
                    reply.clarification_id,
                    seal(cipher, context, Content(text=reply.answer)),
                ),
            )
            db.execute(
                """UPDATE app.conversations SET updated_at=clock_timestamp()
                   WHERE user_id=%s AND conversation_id=%s""",
                (owner.id, conversation_id),
            )
            identity.guard_write(db, owner.id, owner.login_session_id)
            resumed_result = (
                public.Run(
                    request_id=request_id,
                    run_id=run_id,
                    conversation_id=conversation_id,
                    user_context=public.UserContext(
                        owner.id,
                        position=owner.position,
                        account_unit_id=owner.unit.id if owner.unit else None,
                        account_unit_name=owner.unit.name if owner.unit else None,
                        form_of_address=owner.form_of_address,
                    ),
                    question=question,
                    as_of=updated["as_of"],
                    release=release_obj,
                ),
                int(updated["last_event_id"]),
                start,
            )
    if resumed_result is None:
        for _, exp_rel in expired:
            if exp_rel is not None:
                stop_idle(pool, request_id, exp_rel)
        raise HTTPException(409, "Yêu cầu làm rõ không còn hiệu lực hoặc đã được tiếp tục.")
    return resumed_result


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
        clarify_timeout: float = DEFAULT_CLARIFY_TIMEOUT,
    ):
        self.pool = pool
        self.cipher = cipher
        self.ai = ai
        self.executing: dict[UUID, public.Assistant] = {}
        self.tasks = tasks
        self.event_ttl = event_ttl
        self.heartbeat_seconds = heartbeat_seconds
        self.streams: dict[UUID, Stream] = {}
        self.admissions: WeakValueDictionary[UUID, asyncio.Lock] = WeakValueDictionary()
        self.concurrency = concurrency
        self.queue_size = queue_size
        self.queue_timeout = queue_timeout
        self.clarify_timeout = clarify_timeout
        self.active: dict[UUID, UUID] = {}
        self.waiting: dict[UUID, tuple[UUID, asyncio.Event, float]] = {}
        self.pending_failures: dict[UUID, tuple[UUID, float | None, float]] = {}
        self.expiry_timers: dict[UUID, asyncio.TimerHandle] = {}

    def close(self) -> None:
        for handle in list(self.expiry_timers.values()):
            handle.cancel()
        self.expiry_timers.clear()

    def clear_expiry(self, run_id: UUID) -> None:
        if handle := self.expiry_timers.pop(run_id, None):
            handle.cancel()

    def schedule_expiry(self, run_id: UUID, release_id: UUID | None, delay: float) -> None:
        self.clear_expiry(run_id)
        loop = asyncio.get_running_loop()

        def trigger() -> None:
            self.expiry_timers.pop(run_id, None)
            self.tasks.create_task(self._expire_waiting(run_id, release_id))

        self.expiry_timers[run_id] = loop.call_later(max(0.0, delay), trigger)

    async def _expire_waiting(self, run_id: UUID, release_id: UUID | None) -> None:
        def expire_once() -> tuple[bool, float | None]:
            with self.pool.connection() as db:
                if registry.expire_clarifications(db, run_id=run_id):
                    return True, None
                # The event loop can wake before PostgreSQL's clock reaches the deadline.
                row = db.execute(
                    """SELECT EXTRACT(EPOCH FROM clarify_expires_at - clock_timestamp())::float8 AS rem_s
                       FROM app.runs WHERE run_id=%s AND execution='waiting_clarification'""",
                    (run_id,),
                ).fetchone()
                return False, float(row["rem_s"]) if row else None

        try:
            expired, remaining = await run_in_threadpool(expire_once)
            if remaining is not None and run_id not in self.expiry_timers:
                self.schedule_expiry(run_id, release_id, remaining)
            if expired and release_id is not None:
                await run_in_threadpool(stop_idle, self.pool, str(uuid4()), release_id)
        except Exception:  # noqa: BLE001 - background timer must never break TaskGroup
            logger.error(json.dumps({"event": "clarify_expiry_failed"}))

    async def recover_waiting(self) -> None:
        """Recover unexpired waiting clarifications after API restart before any target reuse."""

        def load_waiting() -> tuple[list[dict[str, object]], list[tuple[UUID, UUID | None]]]:
            with self.pool.connection() as db:
                expired = registry.expire_clarifications(db)
                rows = db.execute(
                    """SELECT run_id, conversation_id, release_id,
                              EXTRACT(EPOCH FROM clarify_expires_at - clock_timestamp())::float8 AS rem_s
                       FROM app.runs
                       WHERE execution='waiting_clarification'"""
                ).fetchall()
                return [dict(r) for r in rows], expired

        rows, expired = await run_in_threadpool(load_waiting)
        loaded_at = perf_counter()
        for _, rel_id in expired:
            if rel_id is not None:
                await run_in_threadpool(stop_idle, self.pool, str(uuid4()), rel_id)
        for row in rows:
            run_id = row["run_id"]
            conversation_id = row["conversation_id"]
            release_id = row["release_id"]
            rem_s = row["rem_s"]
            assert isinstance(run_id, UUID) and isinstance(conversation_id, UUID)
            assert isinstance(rem_s, float)
            assert release_id is None or isinstance(release_id, UUID)
            valid = await self.ai.has_pending_clarification(conversation_id, run_id)
            if valid:
                self.schedule_expiry(run_id, release_id, rem_s - (perf_counter() - loaded_at))
            else:

                def mark_orphan(target_run: UUID = run_id) -> None:
                    with self.pool.connection() as db:
                        db.execute(
                            """UPDATE app.runs
                               SET execution='interrupted',
                                   status=NULL,
                                   abstain_reason=NULL,
                                   clarify_event_id=NULL,
                                   clarify_expires_at=NULL,
                                   duration_ms=EXTRACT(EPOCH FROM clock_timestamp()-started_at)*1000
                               WHERE run_id=%s AND execution='waiting_clarification'""",
                            (target_run,),
                        )

                await run_in_threadpool(mark_orphan)
                if release_id is not None:
                    await run_in_threadpool(stop_idle, self.pool, str(uuid4()), release_id)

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
                    self._drop_stream(run.run_id, stream)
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

    async def resume(
        self, owner: identity.UserProfile, run_id: UUID, request_id: str, reply: ClarificationReply
    ) -> Resumed:
        resumed_run, last_event_id, start = await run_in_threadpool(
            record_clarification_reply,
            self.pool,
            self.cipher,
            owner=owner,
            run_id=run_id,
            request_id=request_id,
            reply=reply,
        )
        self.clear_expiry(run_id)
        stream = Stream(self.heartbeat_seconds, base_id=last_event_id)
        self.streams[run_id] = stream
        self.tasks.create_task(self.dispatch(resumed_run, stream, start, reply=reply.answer))
        return Resumed(run_id=run_id, last_event_id=last_event_id)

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
        self.executing.get(run_id, self.ai).cancel_run(run_id)

    async def dispatch(
        self, run: public.Run, stream: Stream, start: float, *, reply: str | None = None
    ) -> None:
        try:
            await self.schedule(run, stream, start, reply=reply)
        finally:
            if run.release:
                # Only the cancelled producer owns draining. Earlier clarification
                # waves share its run_id and may finish cleanup after it resumes.
                cancelled = stream.items and stream.items[-1].event == "run.cancelled"
                await run_in_threadpool(
                    stop_idle,
                    self.pool,
                    run.request_id,
                    run.release.release_id,
                    run.run_id if cancelled else None,
                )

    async def schedule(
        self, run: public.Run, stream: Stream, start: float, *, reply: str | None = None
    ) -> None:
        if stream.closed:
            self.expire(run.run_id, stream)
            return
        thread = run.thread_id
        deadline = None
        if self.available(thread):
            self.active[thread] = run.run_id
        elif len(self.waiting) >= self.queue_size:
            await self.produce(run, stream, start, "queue_full", reply=reply)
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
                    await self.produce(run, stream, start, "queue_timeout", reply=reply)
                    return
            if self.active.get(thread) != run.run_id:
                self.expire(run.run_id, stream)
                return
        try:
            # A cancellation may be committing while a predecessor releases the slot.
            async with stream.transition:
                expired = deadline is not None and asyncio.get_running_loop().time() >= deadline
            await self.produce(
                run, stream, start, "queue_timeout" if expired else None, reply=reply
            )
        finally:
            self.release(thread)

    def _drop_stream(self, run_id: UUID, stream: Stream) -> None:
        if self.streams.get(run_id) is stream:
            self.streams.pop(run_id, None)

    def expire(self, run_id: UUID, stream: Stream) -> None:
        asyncio.get_running_loop().call_later(self.event_ttl, self._drop_stream, run_id, stream)

    def record_cancel(
        self, run_id: UUID, owner: identity.UserProfile, progress: float | None
    ) -> Started | None:
        with self.pool.connection() as db:
            result = db.execute(
                """UPDATE app.runs r SET execution='cancelled', status=NULL, abstain_reason=NULL,
                          clarify_event_id=NULL, clarify_expires_at=NULL,
                          first_progress_ms=COALESCE(r.first_progress_ms, %s),
                          draining=(r.release_id IS NOT NULL),
                          duration_ms=EXTRACT(EPOCH FROM clock_timestamp()-started_at)*1000
                   FROM app.conversations c WHERE r.conversation_id=c.conversation_id
                   AND r.run_id=%s AND c.user_id=%s AND r.execution='running'
                   RETURNING r.run_id, r.release_id""",
                (progress, run_id, owner.id),
            ).fetchone()
            identity.guard_write(db, owner.id, owner.login_session_id)
            return Started(**result) if result else None

    def record_cancel_waiting(
        self, run_id: UUID, owner: identity.UserProfile, clarification_id: str | None
    ) -> tuple[bool, UUID | None, list[tuple[UUID, UUID | None]]]:
        with self.pool.connection() as db:
            lock_owned_run(db, run_id, owner.id)
            expired = registry.expire_clarifications(db, run_id=run_id)
            result = db.execute(
                """UPDATE app.runs r
                   SET execution='cancelled',
                       status=NULL,
                       abstain_reason=NULL,
                       clarify_event_id=NULL,
                       clarify_expires_at=NULL,
                       draining=false,
                       duration_ms=EXTRACT(EPOCH FROM clock_timestamp()-started_at)*1000
                   FROM app.conversations c
                   WHERE r.conversation_id=c.conversation_id
                     AND r.run_id=%s AND c.user_id=%s
                     AND r.execution='waiting_clarification'
                     AND (%s::text IS NULL OR r.clarify_event_id=%s)
                     AND r.clarify_expires_at > clock_timestamp()
                   RETURNING r.release_id""",
                (run_id, owner.id, clarification_id, clarification_id),
            ).fetchone()
            identity.guard_write(db, owner.id, owner.login_session_id)
            return (result is not None), (result["release_id"] if result else None), expired

    def _insert_reply(
        self, db: identity.DB, run: public.Run, content: Content, clarify_id: str | None = None
    ) -> None:
        user_id = run.user_context.user_id
        seq = next_turn(db, run.run_id)
        kind = "clarify" if clarify_id is not None else "answer"
        context = message_context(
            user_id,
            run.conversation_id,
            run.run_id,
            "assistant",
            turn_seq=seq,
            message_kind=kind,
            clarification_id=clarify_id,
        )
        inserted = db.execute(
            """INSERT INTO app.messages
                   (run_id, role, turn_seq, message_kind, clarification_id, content)
               SELECT r.run_id, 'assistant', %s, %s, %s, %s FROM app.runs r
               JOIN app.conversations c USING (conversation_id)
               WHERE r.run_id=%s AND c.user_id=%s AND r.execution='running'""",
            (seq, kind, clarify_id, seal(self.cipher, context, content), run.run_id, user_id),
        )
        if inserted.rowcount != 1:
            raise ValueError("Lượt hỏi không còn hiệu lực.")
        # Include deferred checks in the timing of this transaction.
        db.execute("SET CONSTRAINTS ALL IMMEDIATE")

    def save_clarification(
        self,
        run: public.Run,
        clarify: public.ClarificationRequest,
        clarify_event_id: int,
        final_event_id: int,
        progress: float | None,
    ) -> datetime:
        user_id = run.user_context.user_id
        content = Content(
            text=clarify.question,
            citations=list(clarify.citations),
            missing_facts=list(clarify.missing_facts),
            clarify_options=list(clarify.options),
        )
        clarify_id = str(clarify_event_id)
        with self.pool.connection() as db:
            self._insert_reply(db, run, content, clarify_id)
            row = db.execute(
                """UPDATE app.runs r
                   SET execution='waiting_clarification',
                       as_of=%s,
                       status='CLARIFY',
                       abstain_reason=%s,
                       model_profile=%s,
                       policy_version=%s,
                       policy_action=%s,
                       trace=%s,
                       clarify_event_id=%s,
                       clarify_expires_at=clock_timestamp() + make_interval(secs => %s),
                       last_event_id=%s,
                       first_progress_ms=COALESCE(r.first_progress_ms, %s),
                       duration_ms=EXTRACT(EPOCH FROM clock_timestamp()-started_at)*1000
                   FROM app.conversations c
                   WHERE r.conversation_id=c.conversation_id
                     AND r.run_id=%s AND c.user_id=%s AND r.execution='running'
                   RETURNING r.clarify_expires_at""",
                (
                    run.as_of,
                    clarify.reason,
                    clarify.model_profile,
                    clarify.policy_version,
                    clarify.policy_action,
                    Jsonb(clarify.trace.model_dump()) if clarify.trace is not None else None,
                    clarify_id,
                    self.clarify_timeout,
                    final_event_id,
                    progress,
                    run.run_id,
                    user_id,
                ),
            ).fetchone()
            if not row or row["clarify_expires_at"] is None:
                raise ValueError("Không ghi được yêu cầu làm rõ.")
            db.execute(
                """UPDATE app.conversations SET updated_at=clock_timestamp()
                   WHERE user_id=%s AND conversation_id=%s""",
                (user_id, run.conversation_id),
            )
            expires_at: datetime = row["clarify_expires_at"]
            return expires_at

    def save(
        self, run: public.Run, answer: public.Answer, progress: float | None, start: float
    ) -> public.ContactGuidance | None:
        user_id = run.user_context.user_id
        content = Content(
            text=answer.text,
            question_standalone=answer.question_standalone,
            claims=list(answer.claims),
            citations=list(answer.citations),
        )
        stream = self.streams.get(run.run_id)
        final_event_id = (
            stream.next_id + (2 if answer.citations else 1) if stream is not None else 0
        )
        with self.pool.connection() as db:
            content.contact_guidance = contact_guidance(db, run, answer)
            self._insert_reply(db, run, content)
            first_content = (perf_counter() - start) * 1000
            finished = db.execute(
                """UPDATE app.runs r SET execution='completed', status=%s, abstain_reason=%s,
                          as_of=%s, model_profile=%s, policy_version=%s, policy_action=%s, trace=%s,
                          clarify_event_id=NULL, clarify_expires_at=NULL,
                          last_event_id=GREATEST(r.last_event_id, %s),
                          first_progress_ms=COALESCE(r.first_progress_ms, %s),
                          first_content_ms=%s, duration_ms=%s
                   FROM app.conversations c WHERE r.conversation_id=c.conversation_id
                   AND r.run_id=%s AND c.user_id=%s AND r.execution='running'""",
                (
                    answer.status,
                    answer.reason,
                    run.as_of,
                    answer.model_profile,
                    answer.policy_version,
                    answer.policy_action,
                    Jsonb(answer.trace.model_dump()) if answer.trace is not None else None,
                    final_event_id,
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

        return content.contact_guidance

    def _write_failed(
        self, db: identity.DB, run_id: UUID, user_id: UUID, progress: float | None, duration: float
    ) -> None:
        db.execute(
            """UPDATE app.runs r SET execution='failed',
                      first_progress_ms=COALESCE(r.first_progress_ms,%s), duration_ms=%s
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

    def has_unfinished_clarification(self, run: public.Run) -> bool:
        # Another turn can enter the queue before the preceding turn interrupts.
        with self.pool.connection() as db:
            return (
                db.execute(
                    """SELECT 1 FROM app.runs r JOIN app.conversations c USING (conversation_id)
                   WHERE c.user_id=%s AND r.conversation_id=%s AND r.run_id<>%s
                     AND r.execution IN ('waiting_clarification', 'running')
                     AND r.last_event_id > 0""",
                    (run.user_context.user_id, run.conversation_id, run.run_id),
                ).fetchone()
                is not None
            )

    def memory_sources(self, run: public.Run) -> list[Message]:
        with self.pool.connection() as db:
            messages = read_messages(
                db, self.cipher, run.user_context.user_id, run.conversation_id, only_run=run.run_id
            )
        return [m for m in messages[run.conversation_id] if m.role == "user"]

    async def remember(
        self, run: public.Run, memories: public.PersonalMemory, personal: tuple[bool, ...]
    ) -> None:
        try:
            sources = await run_in_threadpool(self.memory_sources, run)
            if len(sources) != len(personal):
                return
            for source, own in zip(sources, personal, strict=True):
                if own:
                    await memories.remember(run, source.message_id, source.created_at, source.text)
        except Exception:  # noqa: BLE001 - isolate extraction after commit without logging private text
            logger.warning('{"event":"memory_update_failed"}')

    async def produce(
        self,
        run: public.Run,
        stream: Stream,
        start: float,
        busy: str | None = None,
        *,
        reply: str | None = None,
    ) -> None:
        try:
            answer: public.Answer | None = None
            clarify: public.ClarificationRequest | None = None
            if stream.closed:
                return
            if (
                not busy
                and reply is None
                and await run_in_threadpool(self.has_unfinished_clarification, run)
            ):
                busy = "clarification_pending"
            if stream.closed:  # Cancellation can commit during the admission read.
                return
            ai = self.ai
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
                # An administrator can replace the runtime while this turn is streaming.
                self.executing[run.run_id] = ai
                events = ai.resume_run(run, reply) if reply is not None else ai.start_run(run)
                async for event in events:
                    if (
                        isinstance(event, (public.Answer, public.ClarificationRequest))
                        and event.as_of
                    ):
                        run = replace(run, as_of=event.as_of)
                    if isinstance(event, public.Answer):
                        answer = event
                    elif isinstance(event, public.ClarificationRequest):
                        clarify = event
                    else:
                        stream.progress(event, start)
            if (answer is None and clarify is None) or (not busy and stream.first_progress is None):
                raise ValueError("Thiếu kết quả.")
            if clarify is not None:
                clarify_event_id = stream.next_id
                final_event_id = clarify_event_id + (2 if clarify.citations else 1)
                expires_at = await run_in_threadpool(
                    self.save_clarification,
                    run,
                    clarify,
                    clarify_event_id,
                    final_event_id,
                    stream.first_progress,
                )
                stream.emit(
                    Clarify(
                        clarification_id=str(clarify_event_id),
                        question=clarify.question,
                        missing_facts=list(clarify.missing_facts),
                        options=list(clarify.options),
                        expires_at=expires_at,
                    )
                )
                if clarify.citations:
                    stream.emit(Citations(as_of=run.as_of, citations=list(clarify.citations)))
                stream.emit(Completed(status="CLARIFY", abstain_reason=clarify.reason))
                self.schedule_expiry(
                    run.run_id,
                    run.release.release_id if run.release else None,
                    self.clarify_timeout,
                )
            else:
                assert answer is not None
                guidance = await run_in_threadpool(
                    self.save, run, answer, stream.first_progress, start
                )
                stream.emit(
                    Delta(
                        text=answer.text,
                        segment_id="s1",
                        claim_ids=[c.claim_id for c in answer.claims],
                    )
                )
                if answer.citations:
                    stream.emit(Citations(as_of=run.as_of, citations=list(answer.citations)))
                stream.emit(
                    Completed(
                        status=answer.status,
                        abstain_reason=answer.reason,
                        contact_guidance=guidance,
                    )
                )
                if ai.memories and any(answer.personal_sources):
                    self.tasks.create_task(self.remember(run, ai.memories, answer.personal_sources))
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
            self.executing.pop(run.run_id, None)
            stream.close()
            self.expire(run.run_id, stream)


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


@router.post("/runs/{run_id}/clarification", operation_id="submitClarification", status_code=202)
async def submit_clarification(
    request: Request, user: Owner, run_id: UUID, body: ClarificationReply
) -> Resumed:
    runs: Runs = request.app.state.runs
    return await runs.resume(user, run_id, request.state.request_id, body)


@router.get("/runs/{run_id}", operation_id="getRun")
def get_run(request: Request, user: Owner, run_id: UUID) -> RunInfo:
    pool: identity.Pool = request.app.state.pool
    runs: Runs = request.app.state.runs
    runs.reconcile_failed(user.id)
    with pool.connection() as db:
        expired = registry.expire_clarifications(db, run_id=run_id, user_id=user.id)
        row = db.execute(
            """SELECT r.run_id, r.request_id, r.execution, r.status, r.abstain_reason,
                      r.model_profile, r.as_of, r.release_id, r.policy_version,
                      r.policy_action, r.trace, r.clarify_event_id AS clarification_id,
                      r.clarify_expires_at, r.last_event_id, r.first_progress_ms,
                      r.first_content_ms, r.duration_ms
               FROM app.runs r JOIN app.conversations c USING (conversation_id)
               WHERE c.user_id=%s AND r.run_id=%s""",
            (user.id, run_id),
        ).fetchone()
    for exp_run, exp_rel in expired:
        runs.clear_expiry(exp_run)
        if exp_rel is not None:
            stop_idle(pool, request.state.request_id, exp_rel)
    if not row:
        raise HTTPException(404, "Không tìm thấy lượt hỏi.")
    return RunInfo(**row, queued=run_id in runs.waiting)


@router.post("/runs/{run_id}/cancel", operation_id="cancelRun")
async def cancel(
    request: Request, user: Owner, run_id: UUID, clarification_id: ClarificationId | None = None
) -> RunInfo:
    runs: Runs = request.app.state.runs
    stream = runs.streams.get(run_id)
    cancelled_running = False
    if clarification_id is None and stream and not stream.closed:
        async with stream.transition:
            if not stream.closed:
                started = await run_in_threadpool(
                    runs.record_cancel, run_id, user, stream.first_progress
                )
                if started:
                    cancelled_running = True
                    # Reconciliation may see the committed run before submit resumes.
                    if not stream.items and stream.base_id == 0:
                        stream.emit(started)
                    runs.cancel(run_id)
    if not cancelled_running:
        cancelled_waiting, release_id, expired = await run_in_threadpool(
            runs.record_cancel_waiting, run_id, user, clarification_id
        )
        for exp_run, exp_rel in expired:
            runs.clear_expiry(exp_run)
            if exp_rel is not None:
                await run_in_threadpool(stop_idle, runs.pool, request.state.request_id, exp_rel)
        if not cancelled_waiting and clarification_id is not None:
            raise HTTPException(409, "Yêu cầu làm rõ không còn hiệu lực hoặc đã được tiếp tục.")
        if cancelled_waiting:
            runs.clear_expiry(run_id)
            if release_id is not None:
                await run_in_threadpool(stop_idle, runs.pool, request.state.request_id, release_id)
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
    if stream is None or after_id > stream.last_id or (raw and after_id < stream.base_id):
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
