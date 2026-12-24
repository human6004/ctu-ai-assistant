"""PostgreSQL boundary between the API and Builder."""

from typing import Literal
from uuid import UUID

from psycopg import Connection
from psycopg.rows import DictRow
from psycopg.types.json import Jsonb
from pydantic import BaseModel

type DB = Connection[DictRow]


class IntakeError(BaseModel):
    record: int | None
    field: str
    code: str


class PublicMetadata(BaseModel):
    number: str
    title: str


class Exclusion(BaseModel):
    record: int
    reason: Literal["restricted", "unknown"]
    metadata: PublicMetadata | None


class OmittedReference(BaseModel):
    record: int
    position: int


class Report(BaseModel):
    accepted: list[int] = []
    excluded: list[Exclusion] = []
    omitted_references: list[OmittedReference] = []
    errors: list[IntakeError] = []


class BuildJob(BaseModel):
    job_id: UUID
    state: Literal[
        "Draft", "Validated", "Planned", "Writing", "Readback", "Verified", "Approved", "Failed"
    ]
    progress: Literal["queued", "checking", "finished", "embedding", "writing"]
    report: Report | None
    staging: dict[str, object] | None = None


def enqueue(db: DB, snapshot_id: UUID) -> BuildJob | None:
    row = db.execute(
        """INSERT INTO app.build_jobs (snapshot_id, snapshot_hash, target, version, embedding)
           SELECT s.snapshot_id, s.snapshot_hash,
                  CASE WHEN b.active_target='neo4j-blue' THEN 'neo4j-green' ELSE 'neo4j-blue' END,
                  b.version, b.embedding
           FROM app.data_snapshots s CROSS JOIN app.build_settings b
           WHERE s.snapshot_id=%s
           RETURNING job_id, state, progress, report""",
        (snapshot_id,),
    ).fetchone()
    return BuildJob(**row) if row else None


def get_job(db: DB, job_id: UUID) -> BuildJob | None:
    row = db.execute(
        "SELECT job_id, state, progress, report, staging FROM app.build_jobs WHERE job_id=%s",
        (job_id,),
    ).fetchone()
    return BuildJob(**row) if row else None


def claim(db: DB) -> DictRow | None:
    return db.execute(
        """UPDATE app.build_jobs SET progress='checking'
           WHERE job_id=(
               SELECT job_id FROM app.build_jobs WHERE state='Draft' AND progress='queued'
               ORDER BY created_at, job_id FOR UPDATE SKIP LOCKED LIMIT 1
           )
           RETURNING job_id, snapshot_hash, version"""
    ).fetchone()


def finish(db: DB, job_id: UUID, report: Report) -> None:
    db.execute(
        """UPDATE app.build_jobs SET state=%s, progress='finished', report=%s
           WHERE job_id=%s AND state='Draft' AND progress='checking'""",
        ("Failed" if report.errors else "Validated", Jsonb(report.model_dump()), job_id),
    )


def lock_graph(db: DB, job_id: UUID, *, readback: bool = False) -> DictRow | None:
    # The dedicated worker connection owns this lock until it closes, including on crash.
    locked = db.execute(
        "SELECT pg_try_advisory_lock(707,hashtext(target)) AS ok FROM app.build_jobs WHERE job_id=%s",
        (job_id,),
    ).fetchone()
    if not locked or not locked["ok"]:
        return None
    return db.execute(
        """SELECT target,release_id,snapshot_hash,embedding,version,report,staging FROM app.build_jobs
           WHERE job_id=%s AND state=ANY(%s)""",
        (job_id, ["Readback"] if readback else ["Validated", "Planned", "Writing"]),
    ).fetchone()


def writable_database(db: DB, job_id: UUID, target: str) -> str | None:
    row = db.execute(
        "SELECT database_id FROM app.writable_graphs WHERE job_id=%s AND target=%s",
        (job_id, target),
    ).fetchone()
    return row["database_id"] if row else None


def update_staging(
    db: DB,
    job_id: UUID,
    state: Literal["Planned", "Writing", "Readback", "Verified", "Failed"],
    report: Report,
    info: dict[str, object] | None,
) -> None:
    progress = {"Planned": "embedding", "Writing": "writing"}.get(state, "finished")
    cursor = db.execute(
        """UPDATE app.build_jobs SET state=%s, progress=%s, report=%s, staging=%s
           WHERE job_id=%s AND state IN ('Validated','Planned','Writing','Readback')""",
        (state, progress, Jsonb(report.model_dump()), Jsonb(info) if info else None, job_id),
    )
    if cursor.rowcount != 1:
        raise RuntimeError("Build job no longer writable")


def baseline(db: DB) -> DictRow:
    row = db.execute("SELECT * FROM app.release_baseline").fetchone()
    if not row:
        raise ValueError("Missing build settings")
    return row


def approve(db: DB, release_id: UUID, actor: UUID) -> BuildJob | None:
    row = db.execute("SELECT app.approve_release(%s,%s) AS job_id", (release_id, actor)).fetchone()
    if row and row["job_id"]:
        return get_job(db, row["job_id"])
    return None
