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
        "Draft",
        "Validated",
        "Planned",
        "Writing",
        "Readback",
        "Verified",
        "Approved",
        "Active",
        "Retired",
        "Failed",
    ]
    progress: Literal["queued", "checking", "finished", "embedding", "writing"]
    report: Report | None
    staging: dict[str, object] | None = None


def enqueue(db: DB, snapshot_id: UUID) -> BuildJob | None:
    db.execute("SELECT app.hold_pointer()")
    expire_clarifications(db)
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


def switch(db: DB, release_id: UUID, actor: UUID, rollback: bool) -> BuildJob | None:
    row = db.execute(
        "SELECT app.switch_release(%s,%s,%s) AS job_id", (release_id, actor, rollback)
    ).fetchone()
    return get_job(db, row["job_id"]) if row and row["job_id"] else None


def candidate(db: DB, release_id: UUID, rollback: bool) -> DictRow | None:
    row = db.execute(
        """SELECT CASE WHEN j.state=%s AND t.job_id IS NOT NULL
                   THEN pg_try_advisory_xact_lock(707,hashtext(j.target)) ELSE false END AS locked
           FROM app.build_jobs j LEFT JOIN app.graph_targets t USING (job_id,target)
           WHERE j.release_id=%s""",
        ("Retired" if rollback else "Approved", release_id),
    ).fetchone()
    if not row:
        raise LookupError
    if not row["locked"]:
        return None
    # Fresh snapshot after GraphLock: a later build can replace even an Approved job.
    return db.execute(
        """SELECT j.target,t.database_id,j.staging->>'graph_hash' AS graph_hash
           FROM app.build_jobs j JOIN app.graph_targets t USING (target,job_id)
           WHERE j.release_id=%s AND j.state=%s AND j.staging->>'release_id'=j.release_id::text
           AND j.staging->>'snapshot_hash'=j.snapshot_hash AND j.staging->'embedding'=j.embedding
           AND app.release_checked(j.staging->'verification'->'questions')
           AND j.staging->>'graph_hash' IS NOT NULL""",
        (release_id, "Retired" if rollback else "Approved"),
    ).fetchone()


def pin(db: DB) -> DictRow | None:
    pointer = db.execute("SELECT app.hold_pointer() AS release_id").fetchone()
    if not pointer or not pointer["release_id"]:
        return None
    row = db.execute(
        """SELECT j.release_id,j.target,j.embedding FROM app.build_jobs j
           JOIN app.graph_targets t USING (target,job_id)
           JOIN app.build_settings s ON s.active_target=j.target
           WHERE j.release_id=%s AND j.state='Active'""",
        (pointer["release_id"],),
    ).fetchone()
    if not row:
        raise ValueError("Active release unavailable")
    db.execute("SELECT pg_advisory_xact_lock_shared(707,hashtext(%s))", (row["target"],))
    return row


def pinned_release(db: DB, release_id: UUID) -> DictRow | None:
    """Resolve a previously pinned release (even if Retired) and hold a shared GraphLock."""
    row = db.execute(
        """SELECT j.release_id, j.target, j.embedding
           FROM app.build_jobs j
           JOIN app.graph_targets t USING (target, job_id)
           WHERE j.release_id=%s""",
        (release_id,),
    ).fetchone()
    if not row:
        return None
    db.execute("SELECT pg_advisory_xact_lock_shared(707,hashtext(%s))", (row["target"],))
    return row


def expire_clarifications(
    db: DB,
    *,
    conversation_id: UUID | None = None,
    run_id: UUID | None = None,
    user_id: UUID | None = None,
) -> list[tuple[UUID, UUID | None]]:
    """Conditionally transition overdue waiting_clarification runs to expired."""
    rows = db.execute(
        """UPDATE app.runs
           SET execution='expired',
               status=NULL,
               abstain_reason=NULL,
               clarify_event_id=NULL,
               clarify_expires_at=NULL,
               draining=false,
               duration_ms=EXTRACT(EPOCH FROM clock_timestamp()-started_at)*1000
           WHERE execution='waiting_clarification'
             AND (clarify_expires_at IS NULL OR clarify_expires_at <= clock_timestamp())
             AND (%s::uuid IS NULL OR conversation_id=%s)
             AND (%s::uuid IS NULL OR run_id=%s)
             AND (%s::uuid IS NULL OR conversation_id IN (
                 SELECT conversation_id FROM app.conversations WHERE user_id=%s
             ))
           RETURNING run_id, release_id""",
        (conversation_id, conversation_id, run_id, run_id, user_id, user_id),
    ).fetchall()
    return [(row["run_id"], row["release_id"]) for row in rows]


def release_run(db: DB, run_id: UUID) -> None:
    # A cancelled run holds its target until the producer has unwound.
    db.execute("UPDATE app.runs SET draining=false WHERE run_id=%s AND draining", (run_id,))
    db.commit()


def idle_target(db: DB, release_id: UUID | None) -> DictRow | None:
    # A new job might have been assigned since the previous transaction committed.
    row = db.execute(
        """SELECT t.target FROM app.writable_graphs t
                       JOIN app.build_jobs j USING (job_id,target) WHERE j.state IN ('Retired','Failed')
                       AND (%s::uuid IS NULL OR j.release_id=%s)""",
        (release_id, release_id),
    ).fetchone()
    if not row:
        return None
    target = row["target"]
    locked = db.execute(
        "SELECT pg_try_advisory_xact_lock(707,hashtext(%s)) AS ok", (target,)
    ).fetchone()
    if not locked or not locked["ok"]:
        return None
    return db.execute(
        """SELECT target,database_id FROM app.writable_graphs JOIN app.build_jobs USING (job_id,target)
           WHERE target=%s AND state IN ('Retired','Failed')""",
        (target,),
    ).fetchone()
