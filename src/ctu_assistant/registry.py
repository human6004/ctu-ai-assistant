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
    state: Literal["Draft", "Validated", "Failed"]
    progress: Literal["queued", "checking", "finished"]
    report: Report | None


def enqueue(db: DB, snapshot_id: UUID) -> BuildJob | None:
    row = db.execute(
        """INSERT INTO app.build_jobs (snapshot_id, snapshot_hash, target, version)
           SELECT s.snapshot_id, s.snapshot_hash,
                  CASE WHEN b.active_target='neo4j-blue' THEN 'neo4j-green' ELSE 'neo4j-blue' END,
                  b.version
           FROM app.data_snapshots s CROSS JOIN app.build_settings b
           WHERE s.snapshot_id=%s
           RETURNING job_id, state, progress, report""",
        (snapshot_id,),
    ).fetchone()
    return BuildJob(**row) if row else None


def get_job(db: DB, job_id: UUID) -> BuildJob | None:
    row = db.execute(
        "SELECT job_id, state, progress, report FROM app.build_jobs WHERE job_id=%s", (job_id,)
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
