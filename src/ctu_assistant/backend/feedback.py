"""A report grants access to the selected question and answer only."""

from datetime import date, datetime
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from ctu_assistant import audit
from ctu_assistant.ai import public

from . import conversations, identity, releases
from .limits import check_ip

router = APIRouter(dependencies=[Depends(check_ip)])
Reason = Literal["inaccurate", "citation", "system", "other"]
Status = Literal["new", "processing", "resolved"]
VISIBLE = "(%s OR reason IN ('inaccurate','citation'))"
PAGE = 50


class NewFeedback(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    reason: Reason
    note: str = Field(default="", max_length=2000)


class FeedbackUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Status


class FeedbackSummary(BaseModel):
    feedback_id: UUID
    reason: Reason
    status: Status
    created_at: datetime
    updated_at: datetime


class FeedbackDetail(FeedbackSummary):
    question: str
    answer: str
    citations: list[public.Citation]
    as_of: date
    release_id: UUID | None
    note: str


@router.post("/runs/{run_id}/feedback", operation_id="submitFeedback", status_code=204)
def submit(request: Request, user: conversations.Owner, run_id: UUID, body: NewFeedback) -> None:
    pool: identity.Pool = request.app.state.pool
    feedback_id = uuid4()
    note = conversations.seal(
        request.app.state.cipher,
        f"feedback:{feedback_id}:{run_id}".encode(),
        conversations.Content(text=body.note),
    )
    with pool.connection() as db:
        row = db.execute(
            """INSERT INTO app.feedback(feedback_id,run_id,reason,note)
               SELECT %s,r.run_id,%s,%s FROM app.runs r
               JOIN app.conversations c USING(conversation_id)
               JOIN app.messages m USING(run_id)
               WHERE c.user_id=%s AND r.run_id=%s AND r.execution='completed'
                 AND m.message_kind='answer' FOR SHARE OF c
               RETURNING feedback_id""",
            (feedback_id, body.reason, note, user.id, run_id),
        ).fetchone()
        if not row:
            raise HTTPException(404, "Không tìm thấy câu trả lời.")
        identity.guard_write(db, user.id, user.login_session_id)
        audit.record(
            db, request.state.request_id, user.id, "submit_feedback", "success", target=feedback_id
        )


@router.get("/feedback", operation_id="listFeedback")
def reports(
    request: Request, response: Response, credentials: identity.Bearer, cursor: UUID | None = None
) -> list[FeedbackSummary]:
    pool: identity.Pool = request.app.state.pool
    with pool.connection() as db:
        actor = releases.officer(db, request, credentials)
        admin = actor.role == "ADMIN"
        rows = db.execute(
            f"""SELECT feedback_id,reason,status,created_at,updated_at FROM app.feedback
                WHERE {VISIBLE} AND (%s::uuid IS NULL OR (created_at,feedback_id) <
                    (SELECT created_at,feedback_id FROM app.feedback WHERE feedback_id=%s AND {VISIBLE}))
                ORDER BY created_at DESC,feedback_id DESC LIMIT %s""",
            (admin, cursor, cursor, admin, PAGE + 1),
        ).fetchall()
        if len(rows) > PAGE:
            rows.pop()
            response.headers["X-Next-Cursor"] = str(rows[-1]["feedback_id"])
        return [FeedbackSummary(**row) for row in rows]


def selected(
    request: Request, credentials: identity.Bearer, feedback_id: UUID
) -> tuple[identity.UserProfile, FeedbackDetail, conversations.Message]:
    pool: identity.Pool = request.app.state.pool
    cipher = request.app.state.cipher
    with pool.connection() as db:
        actor = releases.officer(db, request, credentials)
        row = db.execute(
            f"""SELECT f.*, c.user_id FROM app.feedback f JOIN app.runs USING(run_id)
                JOIN app.conversations c USING(conversation_id)
                WHERE feedback_id=%s AND {VISIBLE} FOR SHARE OF f""",
            (feedback_id, actor.role == "ADMIN"),
        ).fetchone()
        if not row:
            raise HTTPException(404, "Không tìm thấy phản hồi.")
        run_id = row["run_id"]
        history = conversations.read_messages(db, cipher, row["user_id"], None, only_run=run_id)
        messages = next(iter(history.values()), [])
        question = next((m for m in messages if m.message_kind == "question"), None)
        answer = next((m for m in messages if m.message_kind == "answer"), None)
        if not question or not answer:
            raise HTTPException(404, "Không tìm thấy câu trả lời.")
        note = conversations.read(cipher, f"feedback:{feedback_id}:{run_id}".encode(), row["note"])
        identity.guard_write(db, actor.id, actor.login_session_id)
        detail = FeedbackDetail(
            **FeedbackSummary(**row).model_dump(),
            question=question.text,
            answer=answer.text,
            citations=answer.citations,
            as_of=answer.as_of,
            release_id=answer.release_id,
            note=note.text,
        )
        return actor, detail, answer


@router.get("/feedback/{feedback_id}", operation_id="getFeedback")
def detail(request: Request, credentials: identity.Bearer, feedback_id: UUID) -> FeedbackDetail:
    return selected(request, credentials, feedback_id)[1]


@router.get("/feedback/{feedback_id}/sources/{fragment_id}", operation_id="feedbackSource")
def source(
    request: Request, credentials: identity.Bearer, feedback_id: UUID, fragment_id: str
) -> conversations.DocumentImage | None:
    actor, _, answer = selected(request, credentials, feedback_id)
    release, citation = conversations.verify_source(request, actor, [answer], fragment_id)
    return conversations.citation_image(request, actor, release, citation)


@router.patch("/feedback/{feedback_id}", operation_id="reviewFeedback", status_code=204)
def review(
    request: Request, credentials: identity.Bearer, feedback_id: UUID, body: FeedbackUpdate
) -> None:
    pool: identity.Pool = request.app.state.pool
    request.state.target = feedback_id
    with pool.connection() as db:
        actor = releases.officer(db, request, credentials)
        row = db.execute(
            f"""UPDATE app.feedback SET status=%s,updated_at=clock_timestamp()
                WHERE feedback_id=%s AND {VISIBLE} RETURNING feedback_id""",
            (body.status, feedback_id, actor.role == "ADMIN"),
        ).fetchone()
        if not row:
            raise HTTPException(404, "Không tìm thấy phản hồi.")
        identity.guard_write(db, actor.id, actor.login_session_id)
        audit.record(
            db, request.state.request_id, actor.id, "review_feedback", "success", target=feedback_id
        )
