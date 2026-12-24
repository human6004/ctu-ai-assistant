"""One Builder job per invocation. The snapshot adapter is supplied at composition."""

from pathlib import Path
from uuid import UUID

import psycopg
from neo4j import Driver
from neo4j.exceptions import DriverError, Neo4jError
from psycopg.rows import dict_row

from ctu_assistant import registry
from ctu_assistant.builder import plan, verify, writer
from ctu_assistant.builder.intake import Decoder, Document, validate
from ctu_assistant.models import EmbeddingPort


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
