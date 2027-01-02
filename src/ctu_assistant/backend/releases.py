"""Builder jobs and content approval. The API never reads staging directly."""

import json
import logging
import os
import subprocess
import sys
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from psycopg import Error
from psycopg.errors import UniqueViolation
from pydantic import BaseModel, ConfigDict

from ctu_assistant import audit, registry

from . import identity
from .accounts import admin_profile
from .identity import DB, Bearer, Pool, UserProfile
from .limits import check_ip

JOBS = "/releases/jobs"
router = APIRouter(dependencies=[Depends(check_ip)])


class BuildRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    snapshot_id: UUID
    replace_backup: UUID | None = None


def officer(db: DB, request: Request, credentials: Bearer) -> UserProfile:
    user = identity.authenticated(db, credentials, request, lock=True)
    if identity.require_consent(user).role not in ("ADMIN", "LEGAL_OFFICER"):
        raise HTTPException(403, "Cần quyền nghiệp vụ pháp chế.")
    return user


@router.post(JOBS, status_code=202, operation_id="createBuild")
def create_build(request: Request, credentials: Bearer, body: BuildRequest) -> registry.BuildJob:
    pool: Pool = request.app.state.pool
    request.state.target = body.snapshot_id
    with pool.connection() as db:
        actor = officer(db, request, credentials)
        return enqueue(db, request, actor, body)


def enqueue(db: DB, request: Request, actor: UserProfile, body: BuildRequest) -> registry.BuildJob:
    db.execute("SELECT pg_advisory_xact_lock(709)")
    db.execute("SELECT app.hold_pointer()")
    previous = db.execute("""
        SELECT j.release_id, j.state FROM app.graph_targets t
        JOIN app.build_jobs j USING(job_id,target) CROSS JOIN app.build_settings b
        WHERE t.target IS DISTINCT FROM b.active_target
    """).fetchone()
    if previous and previous["state"] not in ("Failed", "Verified", "Approved", "Retired"):
        raise HTTPException(409, "Đang chuẩn bị bản mới. Vui lòng đợi.")
    if (
        previous
        and previous["state"] == "Retired"
        and body.replace_backup != previous["release_id"]
    ):
        raise HTTPException(409, "Cần xác nhận dùng lại chỗ của bản dự phòng trước khi tiếp tục.")
    try:
        job = registry.enqueue(db, body.snapshot_id)
    except UniqueViolation as exc:
        raise HTTPException(409, "Đang chuẩn bị bản cập nhật khác.") from exc
    if not job:
        raise HTTPException(404, "Không tìm thấy dữ liệu đã duyệt để dựng bản cập nhật.")
    target = db.execute(
        "SELECT target,database_id FROM app.graph_targets WHERE job_id=%s", (job.job_id,)
    ).fetchone()
    if (
        target
        and "CTU_GRAPH_CONTROL" in os.environ
        and control(target["target"], "start") != [target["database_id"]]
    ):
        raise HTTPException(409, "Hãy kiểm tra kho dành cho bản cập nhật.")
    audit.record(
        db, request.state.request_id, actor.id, "create_build", "success", target=job.job_id
    )
    identity.guard_write(db, actor.id, actor.login_session_id)
    return job


@router.get(JOBS + "/{job_id}", operation_id="getBuild")
def get_build(request: Request, credentials: Bearer, job_id: UUID) -> registry.BuildJob:
    pool: Pool = request.app.state.pool
    with pool.connection() as db:
        actor = officer(db, request, credentials)
        job = registry.get_job(db, job_id)
        identity.guard_write(db, actor.id, actor.login_session_id)
        if not job:
            raise HTTPException(404, "Không tìm thấy tác vụ.")
        return job


def require_current(db: DB, release: UUID | None = None) -> None:
    """A Markdown correction invalidates even an already staged copy. Keep explicit restores."""
    db.execute("SELECT pg_advisory_xact_lock(709)")
    if (
        release
        and db.execute(
            """SELECT 1 FROM app.build_jobs j CROSS JOIN app.build_settings b
           WHERE j.release_id=%s AND j.embedding IS DISTINCT FROM b.embedding""",
            (release,),
        ).fetchone()
    ):
        raise HTTPException(409, "Cấu hình tìm kiếm đã thay đổi. Hãy chuẩn bị lại bản cập nhật.")
    if (
        release
        and db.execute(
            """SELECT 1 FROM app.build_jobs j JOIN app.snapshot_revisions s USING(snapshot_id)
        JOIN app.revisions r ON r.id=s.revision JOIN app.catalog c ON c.id=r.document_id
        WHERE j.release_id=%s AND c.data @> '{"withdrawn":true}'
        AND NOT EXISTS (SELECT 1 FROM app.build_jobs past WHERE past.snapshot_id=j.snapshot_id AND past.state='Retired')""",
            (release,),
        ).fetchone()
    ):
        raise HTTPException(409, "Có hồ sơ đã ngừng sử dụng. Hãy dựng lại bản cập nhật.")
    if db.execute(
        """
        WITH chosen AS (
            SELECT DISTINCT ON (r.document_id) r.document_id,r.sequence
            FROM app.revisions r JOIN app.approvals a ON a.revision=r.id
            WHERE %s::uuid IS NULL OR EXISTS (
                SELECT 1 FROM app.snapshot_revisions s JOIN app.build_jobs j USING(snapshot_id)
                WHERE s.revision=r.id AND j.release_id=%s AND NOT EXISTS (
                    SELECT 1 FROM app.build_jobs past WHERE past.snapshot_id=j.snapshot_id
                    AND past.state='Retired'))
            ORDER BY r.document_id,r.sequence DESC
        )
        SELECT 1 FROM chosen c JOIN app.revisions newer USING(document_id)
        LEFT JOIN app.catalog cat ON cat.id=c.document_id
        WHERE newer.sequence>c.sequence AND newer.layout @> '{"stale":true}'
        AND NOT coalesce(cat.data @> '{"withdrawn":true}',false) LIMIT 1
    """,
        (release, release),
    ).fetchone():
        raise HTTPException(409, "Markdown đã thay đổi. Duyệt bản mới và chuẩn bị lại cập nhật.")


@router.post("/releases/{release_id}/approve", operation_id="approveRelease")
def approve_release(request: Request, credentials: Bearer, release_id: UUID) -> registry.BuildJob:
    pool: Pool = request.app.state.pool
    request.state.target = release_id
    with pool.connection() as db:
        actor = officer(db, request, credentials)
        require_current(db, release_id)
        job = registry.approve(db, release_id, actor.id)
        if not job:
            if not db.execute(
                "SELECT 1 FROM app.build_jobs WHERE release_id=%s", (release_id,)
            ).fetchone():
                raise HTTPException(404, "Không tìm thấy bản tri thức.")
            raise HTTPException(409, "Chỉ xác nhận được bản đã kiểm tra và chưa bị thay thế.")
        audit.record(
            db, request.state.request_id, actor.id, "approve_release", "success", target=release_id
        )
        identity.guard_write(db, actor.id, actor.login_session_id)
        return job


@router.post("/releases/{release_id}/activate", operation_id="activateRelease")
def activate(
    request: Request, credentials: Bearer, release_id: UUID, tasks: BackgroundTasks
) -> registry.BuildJob:
    tasks.add_task(stop_idle, request.app.state.pool, request.state.request_id)
    return switch(request, credentials, release_id, rollback=False)


@router.post("/releases/{release_id}/rollback", operation_id="rollbackRelease")
def rollback(
    request: Request, credentials: Bearer, release_id: UUID, tasks: BackgroundTasks
) -> registry.BuildJob:
    tasks.add_task(stop_idle, request.app.state.pool, request.state.request_id)
    try:
        return switch(request, credentials, release_id, rollback=True)
    finally:
        if getattr(request.state, "restart_pending", False):
            stop_idle(request.app.state.pool, request.state.request_id, release_id)


def switch(
    request: Request, credentials: Bearer, release_id: UUID, *, rollback: bool
) -> registry.BuildJob:
    pool: Pool = request.app.state.pool
    request.state.target = release_id
    with pool.connection() as db:
        actor = admin_profile(db, request, credentials, lock=False)
        if not rollback:
            require_current(db, release_id)
        try:
            row = registry.candidate(db, release_id, rollback)
        except LookupError as exc:
            raise HTTPException(404, "Không tìm thấy bản tri thức.") from exc
        if not row:
            raise HTTPException(
                409,
                "Đích đang bận hoặc trạng thái không hợp lệ. Thử lại sau. "
                "Nếu bản này đã bị thay thế, hãy dựng lại từ dữ liệu đã lưu.",
            )
        request.state.restart_pending = rollback
        if control(row["target"], "rollback" if rollback else "inspect") != [
            row["database_id"],
            row["graph_hash"],
        ]:
            raise HTTPException(409, "Nội dung trong kho không khớp bản đã kiểm tra.")
        # Neo4j loses its query plans on restart. Prepare them before moving the pointer.
        request.app.state.warm_reads(row["target"], str(release_id))
        # Shared session locks are compatible with a question pinning the outgoing release.
        role = identity.active_session_role(db, actor.id, actor.login_session_id, lock=True)
        if role is None:
            raise HTTPException(401, "Phiên đăng nhập đã thay đổi.")
        if role != "ADMIN":
            raise HTTPException(403, "Chỉ quản trị viên được áp dụng hoặc khôi phục bản tri thức.")
        job = registry.switch(db, release_id, actor.id, rollback)
        if not job:
            raise HTTPException(409, "Chưa thể đổi bản tri thức.")
        action = "rollback_release" if rollback else "activate_release"
        audit.record(db, request.state.request_id, actor.id, action, "success", target=release_id)
        identity.guard_write(db, actor.id, actor.login_session_id)
    request.state.restart_pending = False
    return job


def control(target: str, command: str = "inspect", expected: str = "") -> list[str]:
    try:
        return subprocess.check_output(
            [sys.executable, os.environ["CTU_GRAPH_CONTROL"], target, command, expected],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=60,
        ).split()
    except (KeyError, OSError, subprocess.SubprocessError) as exc:
        raise HTTPException(503, "Đích đồ thị chưa sẵn sàng.") from exc


def stop_idle(
    pool: Pool, request_id: str, release_id: UUID | None = None, run_id: UUID | None = None
) -> None:
    try:
        with pool.connection() as db:
            if run_id:
                registry.release_run(db, run_id)
            if registry.expire_clarifications(db):
                db.commit()
            target = registry.idle_target(db, release_id)
            if target and os.getenv("CTU_GRAPH_ALWAYS_ON") != "1":
                control(target["target"], "stop", target["database_id"])
    except (HTTPException, Error):
        logging.getLogger("ctu.requests").error(
            json.dumps({"request_id": request_id, "event": "graph_stop_failed"})
        )
