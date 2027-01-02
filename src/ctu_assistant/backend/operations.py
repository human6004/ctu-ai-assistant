"""Read-only administration and audit queries."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from typing import Literal, Self, get_args
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    ValidationInfo,
    field_validator,
    model_validator,
)

from ctu_assistant.audit import Action, Result

from .accounts import admin_profile
from .identity import DB, Bearer, Pool, active_session_role
from .limits import check_ip

router = APIRouter(prefix="/admin", dependencies=[Depends(check_ip)])
SELECT = "SELECT request_id, occurred_at, actor, action, target, result FROM app.audit_log"


TargetLabel = Literal["account", "configuration", "build_job", "release"]


class AuditSearch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    actor: UUID | Literal["anonymous"] | None = None
    target: UUID | TargetLabel | None = None
    action: Action | None = None
    result: Result | None = None
    request_id: UUID | None = None
    since: AwareDatetime | None = None
    until: AwareDatetime | None = None
    cursor: UUID | None = None
    limit: int = Field(default=20, ge=1, le=100, strict=True)

    @field_validator("since", "until", mode="before")
    @classmethod
    def iso_timestamp(cls, value: object) -> object:
        if value is not None and (not isinstance(value, str) or "T" not in value):
            raise ValueError("Cần thời điểm ISO 8601.")
        return value

    @model_validator(mode="after")
    def check_range(self) -> Self:
        if self.since and self.until and self.since >= self.until:
            raise ValueError("Khoảng thời gian không hợp lệ.")
        return self


class AuditEvent(BaseModel):
    request_id: UUID
    occurred_at: datetime
    actor: UUID | Literal["anonymous"] | None
    action: Action | None
    target: UUID | TargetLabel | None
    result: Result

    # The original text columns are unconstrained. Never echo arbitrary legacy text.
    @field_validator("action", mode="before")
    @classmethod
    def known_action(cls, value: str) -> str | None:
        return value if value in get_args(Action) else None

    @field_validator("actor", "target", mode="before")
    @classmethod
    def safe_reference(cls, value: str, info: ValidationInfo) -> str | None:
        labels = ("anonymous",) if info.field_name == "actor" else get_args(TargetLabel)
        if value in labels:
            return value
        try:
            return value if str(UUID(value)) == value else None
        except ValueError:
            return None


class AuditPage(BaseModel):
    items: list[AuditEvent]
    next_cursor: UUID | None


@contextmanager
def admin_reader(request: Request, credentials: Bearer) -> Iterator[DB]:
    pool: Pool = request.app.state.pool
    with pool.connection() as db:
        actor = admin_profile(db, request, credentials, lock=False)
        failure = None
        try:
            yield db
        except HTTPException as exc:
            # Even a missing cursor or event reveals information about the journal.
            failure = exc
        # A slow read must not block logout. Recheck after any wait on the journal.
        role = active_session_role(db, actor.id, actor.login_session_id, lock=True)
        if role is None:
            raise HTTPException(401, "Phiên đăng nhập đã thay đổi.")
        if role != "ADMIN":
            raise HTTPException(403, "Chỉ quản trị viên được xem thông tin này.")
        if failure is not None:
            raise failure


@router.post("/audit/search", operation_id="searchAudit")
def search_audit(request: Request, credentials: Bearer, body: AuditSearch) -> AuditPage:
    with admin_reader(request, credentials) as db:
        before = None
        if body.cursor:
            anchor = db.execute(
                "SELECT occurred_at FROM app.audit_log WHERE request_id=%s", (body.cursor,)
            ).fetchone()
            if not anchor:
                raise HTTPException(422, "Mốc phân trang không hợp lệ.")
            before = anchor["occurred_at"]
        rows = db.execute(
            SELECT
            + """
            WHERE (%(actor)s::text IS NULL OR actor=%(actor)s::text)
              AND (%(target)s::text IS NULL OR target=%(target)s::text)
              AND (%(action)s::text IS NULL OR action=%(action)s)
              AND (%(result)s::text IS NULL OR result=%(result)s)
              AND (%(request_id)s::uuid IS NULL OR request_id=%(request_id)s)
              AND (%(since)s::timestamptz IS NULL OR occurred_at >= %(since)s)
              AND (%(until)s::timestamptz IS NULL OR occurred_at < %(until)s)
              AND (%(cursor)s::uuid IS NULL OR (occurred_at, request_id) < (%(before)s, %(cursor)s))
            ORDER BY occurred_at DESC, request_id DESC LIMIT %(limit)s""",
            {**body.model_dump(), "before": before, "limit": body.limit + 1},
        ).fetchall()
        items = [AuditEvent(**row) for row in rows[: body.limit]]
        return AuditPage(
            items=items, next_cursor=items[-1].request_id if len(rows) > body.limit else None
        )


@router.get("/audit/{request_id}", operation_id="getAuditEvent")
def get_audit_event(request: Request, credentials: Bearer, request_id: UUID) -> AuditEvent:
    with admin_reader(request, credentials) as db:
        row = db.execute(SELECT + " WHERE request_id=%s", (request_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Không tìm thấy sự kiện.")
        return AuditEvent(**row)


class Overview(BaseModel):
    users: int
    documents: int
    questions: int
    pending: int
    feedback: int
    failed_imports: int
    failed_build: bool
    worker: bool
    active: bool
    model: str | None


@router.get("/overview", operation_id="getOverview")
def overview(request: Request, credentials: Bearer) -> Overview:
    with admin_reader(request, credentials) as db:
        # The worker holds advisory lock 708 on its dedicated connection while serving.
        row = db.execute("""
            WITH latest AS (
                SELECT DISTINCT ON (document_id) id FROM app.revisions
                ORDER BY document_id, sequence DESC
            )
            SELECT (SELECT count(*) FROM app.users) AS users,
                (SELECT count(DISTINCT document_id) FROM app.revisions) AS documents,
                (SELECT count(*) FROM app.runs) AS questions,
                (SELECT count(*) FROM latest l LEFT JOIN app.approvals a ON a.revision=l.id
                    WHERE a.revision IS NULL) +
                (SELECT count(*) FROM app.imports i WHERE state IN ('queued','reading','suggesting')
                    AND NOT EXISTS (SELECT FROM app.documents d WHERE d.id=i.id)) AS pending,
                (SELECT count(*) FROM app.feedback WHERE status <> 'resolved') AS feedback,
                (SELECT count(*) FROM app.imports WHERE state='failed') AS failed_imports,
                coalesce((SELECT state='Failed' FROM app.build_jobs ORDER BY created_at DESC LIMIT 1),
                    false) AS failed_build,
                EXISTS (SELECT FROM pg_locks WHERE locktype='advisory' AND granted
                    AND database=(SELECT oid FROM pg_database WHERE datname=current_database())
                    AND classid=0 AND objid=708 AND objsubid=1 AND mode='ExclusiveLock') AS worker,
                EXISTS (SELECT FROM app.build_jobs WHERE state='Active') AS active
        """).fetchone()
        assert row is not None
        model = request.app.state.runs.ai.model
        return Overview(**row, model=model.profile if model else None)
