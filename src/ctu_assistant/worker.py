"""Snapshot registration and the PostgreSQL-backed KG Builder worker."""

import json
import logging
import sys
from contextlib import ExitStack
from pathlib import Path
from time import sleep
from uuid import UUID, uuid4

import psycopg
from neo4j import Driver
from neo4j.exceptions import DriverError, Neo4jError
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row

from ctu_assistant import endpoints, files, registry
from ctu_assistant.builder import plan, verify, writer
from ctu_assistant.builder.intake import Decoder, Document, validate
from ctu_assistant.graph.control import graph_driver
from ctu_assistant.models import EmbeddingPort, EmbeddingProfile


def run_once(dsn: str, root: Path, decode: Decoder) -> bool:
    with psycopg.connect(dsn, autocommit=True, row_factory=dict_row) as db:
        job = registry.claim(db)
        if not job:
            return False
        report = validate(root, job["snapshot_hash"], job["version"], decode)
        registry.finish(db, job["job_id"], report)
        return True


def stage(
    dsn: str,
    root: Path,
    decode: Decoder,
    job_id: UUID,
    targets: dict[str, Driver],
    embeddings: EmbeddingPort,
) -> bool:
    with psycopg.connect(dsn, autocommit=True, row_factory=dict_row) as db:
        job = registry.lock_graph(db, job_id)
        if not job:
            return False
        docs: dict[int, Document] = {}
        report = validate(root, job["snapshot_hash"], job["version"], decode, documents=docs)
        info: dict[str, object] | None = job["staging"]
        try:
            if report.errors or report.model_dump() != job["report"]:
                raise plan.BuildError("input_changed")
            graph = plan.build(root, docs)
            if job["version"] == "manual-v1" and (not docs or graph.pending):
                raise plan.BuildError("missing_or_pending_content")
            provenance = {
                "release_id": str(job["release_id"]),
                "snapshot_hash": job["snapshot_hash"],
            }
            if embeddings.profile.model_dump() != job["embedding"]:
                raise plan.BuildError("profile_mismatch", field="embedding")
            info = writer.describe(graph, graph.manifest(root), job["version"], embeddings.profile)
            info.update(provenance)
            if job["staging"] and job["staging"]["plan_hash"] != info["plan_hash"]:
                raise plan.BuildError("plan_changed", field="manifest")
            registry.update_staging(db, job_id, "Planned", report, info)
            embedded, reused = writer.embed(db, root, graph, embeddings)
            info.update(embedded=embedded, reused=reused)
            info["vectors_hash"] = plan.digest(
                {
                    key: n["props"]["embedding"]
                    for key, n in graph.nodes.items()
                    if n["label"] == "LegalUnitVersion"
                }
            )
            target = job["target"]
            destination = registry.writable_database(db, job_id, target)
            driver = targets.get(target)
            if not destination or not driver:
                raise plan.BuildError("not_writable", field="target")
            writer.preflight(driver, destination)
            registry.update_staging(db, job_id, "Writing", report, info)

            # A broken registry connection releases the session lock. Stop before committing another batch.
            def guard() -> None:
                if registry.writable_database(db, job_id, target) != destination:
                    raise plan.BuildError("not_writable", field="target")

            info["indexes"] = writer.write(
                driver, graph, provenance, embeddings.profile.dimension, guard
            )
            guard()
            info["relations"] = verify.relations(driver, graph)
        except (Neo4jError, DriverError, OSError, ValueError):
            report.errors.append(
                registry.IntakeError(record=None, field="staging", code="write_failed")
            )
        except plan.BuildError as exc:
            report.errors.append(
                registry.IntakeError(record=exc.record, field=exc.field, code=exc.code)
            )
        registry.update_staging(db, job_id, "Failed" if report.errors else "Readback", report, info)
        return True


def verify_release(
    dsn: str, root: Path, decode: Decoder, job_id: UUID, targets: dict[str, Driver]
) -> bool:
    with psycopg.connect(dsn, autocommit=True, row_factory=dict_row) as db:
        job = registry.lock_graph(db, job_id, readback=True)
        if not job:
            return False
        info = job["staging"]
        docs: dict[int, Document] = {}
        report = validate(root, job["snapshot_hash"], job["version"], decode, documents=docs)
        try:
            if report.errors or report.model_dump() != job["report"]:
                raise plan.BuildError("input_changed")
            target = job["target"]
            destination = registry.writable_database(db, job_id, target)
            driver = targets.get(target)
            if not destination or not driver:
                raise plan.BuildError("not_writable", field="target")
            writer.preflight(driver, destination)
            graph = plan.build(root, docs)
            expected = writer.describe(
                graph,
                graph.manifest(root),
                job["version"],
                EmbeddingProfile.model_validate(job["embedding"]),
            )
            expected.update(release_id=str(job["release_id"]), snapshot_hash=job["snapshot_hash"])
            if not info or any(info.get(k) != value for k, value in expected.items()):
                raise plan.BuildError("plan_changed", field="manifest")
            verify.check(driver, graph, info)
            info["diff"] = verify.diff(root, graph, registry.baseline(db))
        # TypeError: staging values of an unexpected shape, e.g. a list id.
        except (Neo4jError, DriverError, OSError, ValueError, TypeError):
            report.errors.append(
                registry.IntakeError(record=None, field="staging", code="verification_failed")
            )
        except plan.BuildError as exc:
            report.errors.append(
                registry.IntakeError(record=exc.record, field=exc.field, code=exc.code)
            )
        registry.update_staging(db, job_id, "Failed" if report.errors else "Verified", report, info)
        return True


def approved_records(data: bytes, version: str) -> list[dict[str, object]]:
    records = json.loads(data, object_pairs_hook=files.unique_fields)
    if version != "manual-v1" or not isinstance(records, list) or not records:
        raise ValueError("Invalid manual snapshot")
    for record in records:
        if (
            not isinstance(record, dict)
            or record.get("approved") is not True
            or record.get("distribution") != "all"
        ):
            raise ValueError("Unapproved document")
    return records


def manual(data: bytes, version: str) -> list[object]:
    records = approved_records(data, version)
    for record in records:
        del record["approved"]
        doc = Document.model_validate(record)
        if (
            doc.method != "manual"
            or any(not rel.verified or rel.unresolved for rel in doc.relations)
            or any(unit.application and not unit.application.verified for unit in doc.units)
            or any(
                not obj.verified
                for group in (
                    doc.forms,
                    doc.procedures,
                    doc.organizations,
                    doc.functions,
                    doc.precedence_rules,
                    [s for p in doc.procedures for s in p.steps],
                )
                for obj in group
            )
        ):
            raise ValueError("Unapproved content")
    return list(records)


def register(dsn: str, root: Path, data: bytes) -> UUID:
    records = approved_records(data, "manual-v1")
    for record in records:
        text = record.pop("source_text")
        if not isinstance(text, str):
            raise TypeError("Invalid source text")
        record["source_hash"] = files.store(root, text.encode())
    digest = files.store(root, json.dumps(records, ensure_ascii=False).encode())
    docs: dict[int, Document] = {}
    report = validate(root, digest, "manual-v1", manual, documents=docs)
    if report.errors or report.excluded or not docs or plan.build(root, docs).pending:
        raise ValueError("Kiểm tra lại bản trích và phê duyệt.")
    snapshot = uuid4()
    with psycopg.connect(dsn) as db:
        db.execute("INSERT INTO app.data_snapshots VALUES (%s,%s)", (snapshot, digest))
    return snapshot


def serve(dsn: str, root: Path, targets: dict[str, Driver], port: EmbeddingPort) -> None:
    with psycopg.connect(dsn, autocommit=True, row_factory=dict_row) as db:
        lock = db.execute("SELECT pg_try_advisory_lock(708) AS ok").fetchone()
        if not lock or not lock["ok"]:
            raise RuntimeError("Worker already running")
        db.execute(
            "UPDATE app.build_jobs SET progress='queued' WHERE state='Draft' AND progress='checking'"
        )
        while True:
            run_once(dsn, root, manual)
            job = db.execute("""SELECT job_id,state FROM app.build_jobs
                WHERE state IN ('Validated','Planned','Writing','Readback') ORDER BY created_at LIMIT 1""").fetchone()
            if not job:
                sleep(2)
            elif job["state"] == "Readback":
                if not verify_release(dsn, root, manual, job["job_id"], targets):
                    sleep(2)
            elif not stage(dsn, root, manual, job["job_id"], targets, port):
                sleep(2)


if __name__ == "__main__":
    logging.getLogger("neo4j.notifications").setLevel(logging.ERROR)
    root = Path("/var/lib/ctu-files")
    importing = sys.argv[1:] == ["register"]
    password = Path("/run/secrets") / ("pg_password" if importing else "builder_password")
    dsn = make_conninfo(
        host="postgres",
        dbname="ctu",
        user="postgres" if importing else "ctu_builder",
        password=password.read_text().strip(),
    )
    if importing:
        try:
            print(register(dsn, root, sys.stdin.buffer.read()))
        except (ValueError, KeyError, TypeError, AttributeError, plan.BuildError):
            sys.exit("Bản trích không hợp lệ hoặc chưa được duyệt.")
    else:
        port = endpoints.embeddings()
        if not port:
            sys.exit("Missing embedding configuration")
        with ExitStack() as stack:
            targets = {
                "neo4j-" + color: stack.enter_context(graph_driver(color))
                for color in ("blue", "green")
            }
            try:
                serve(dsn, root, targets, port)
            except Exception:  # noqa: BLE001 - keep data out of crash logs
                logging.getLogger(__name__).error(
                    "Worker stopped. Check database, graph and file store."
                )
                sys.exit(1)
