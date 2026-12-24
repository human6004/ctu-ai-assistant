"""Builder jobs and content approval. The API never reads staging directly."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from psycopg.errors import UniqueViolation
from pydantic import BaseModel, ConfigDict

from ctu_assistant import audit, registry

from . import identity
from .identity import DB, Bearer, Pool, UserProfile
from .limits import check_ip

JOBS = "/releases/jobs"
router = APIRouter(dependencies=[Depends(check_ip)])


class BuildRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    snapshot_id: UUID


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
        try:
            job = registry.enqueue(db, body.snapshot_id)
        except UniqueViolation as exc:
            raise HTTPException(409, "Đích staging đang bận.") from exc
        if not job:
            raise HTTPException(404, "Không tìm thấy snapshot sẵn sàng để dựng.")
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


@router.post("/releases/{release_id}/approve", operation_id="approveRelease")
def approve_release(request: Request, credentials: Bearer, release_id: UUID) -> registry.BuildJob:
    pool: Pool = request.app.state.pool
    request.state.target = release_id
    with pool.connection() as db:
        actor = officer(db, request, credentials)
        job = registry.approve(db, release_id, actor.id)
        if not job:
            if not db.execute(
                "SELECT 1 FROM app.build_jobs WHERE release_id=%s", (release_id,)
            ).fetchone():
                raise HTTPException(404, "Không tìm thấy Graph Release.")
            raise HTTPException(409, "Chỉ xác nhận được bản Verified còn trên staging.")
        audit.record(
            db, request.state.request_id, actor.id, "approve_release", "success", target=release_id
        )
        identity.guard_write(db, actor.id, actor.login_session_id)
        return job
