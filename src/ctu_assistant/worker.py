"""Snapshot registration and the PostgreSQL-backed KG Builder worker."""

import asyncio
import json
import logging
import subprocess
import sys
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
from time import sleep
from typing import Any
from uuid import UUID, uuid4

import psycopg
from neo4j import Driver
from neo4j.exceptions import DriverError, Neo4jError
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from ctu_assistant import endpoints, files, ingestion, model_config, pdf, registry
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
        step = "checking"
        try:
            if report.errors or report.model_dump() != job["report"]:
                raise plan.BuildError("input_changed")
            step = "planning"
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
            step = "embedding"
            embedded, reused = writer.embed(db, root, graph, embeddings)
            info.update(embedded=embedded, reused=reused)
            info["vectors_hash"] = plan.digest(
                {
                    key: n["props"]["embedding"]
                    for key, n in graph.nodes.items()
                    if n["label"] == "LegalUnitVersion"
                }
            )
            step = "writing"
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
        if report.errors:
            info = {**(info or {}), "failed_step": step}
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
        if report.errors and info:
            info["failed_step"] = "verification"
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


async def normalize(
    model: endpoints.Chat,
    root: Path,
    blocks: list[dict[str, Any]],
    release: UUID | None,
    proposals: list[tuple[int, int, ingestion.Suggestion]],
    refresh: bool = False,
) -> None:
    texts = [b["markdown"] for b in blocks]
    if not model.allowed(release, *texts):
        raise ValueError("Unapproved model input")
    profile = [
        model.url,
        model.profile,
        model.effort,
        ingestion.PROMPT,
        ingestion.schema(),
    ]
    start = 0
    while start < len(blocks):
        stop = start
        size = 0
        while stop < len(blocks) and blocks[stop]["page"] == blocks[start]["page"]:
            size += len(texts[stop])
            if size > 6000 and stop > start:
                break
            stop += 1
        batch = [(blocks[i]["id"], texts[i]) for i in range(start, stop)]
        digest = sha256(json.dumps([profile, batch]).encode()).hexdigest()
        cache = root / ("suggest-" + digest)
        proposal = None
        if not refresh and cache.is_file():
            try:
                proposal = ingestion.Suggestion.model_validate_json(cache.read_bytes())
            except ValueError:
                pass
        if proposal is None:
            proposal = await ingestion.suggest(model, batch)
            temp = cache.with_suffix(".tmp")
            temp.write_text(proposal.model_dump_json(), encoding="utf8")
            temp.replace(cache)
        proposals.append((start, stop, proposal))
        start = stop


def import_once(dsn: str, root: Path) -> bool:
    with psycopg.connect(dsn, autocommit=True, row_factory=dict_row) as db:
        with db.transaction():
            job = db.execute("""UPDATE app.imports SET state='reading',attempt=gen_random_uuid(),note=NULL
                WHERE id=(SELECT id FROM app.imports WHERE state='queued'
                ORDER BY created_at FOR UPDATE SKIP LOCKED LIMIT 1) RETURNING *""").fetchone()
            if not job:
                return False
            cache = root / ("import-" + job["digest"])
            cache.mkdir(exist_ok=True)
        key = job["id"]
        attempt = job["attempt"]

        def active() -> bool:
            return (
                db.execute(
                    """SELECT 1 FROM app.imports WHERE id=%s AND attempt=%s
                AND state IN ('reading','suggesting')""",
                    (key, attempt),
                ).fetchone()
                is not None
            )

        note = None
        try:
            supplied = job["supplied"] or {}
            cipher = model_config.cipher()
            ocr_options = None
            if cipher:
                ocr, _ = model_config.current(db, cipher, "ocr", worker=True)
                ocr_options = (ocr.language, ocr.psm)
            again = "revision" in supplied
            stale = not supplied.get("auto", True)
            document = None
            if not stale and "content" not in supplied:
                document = (
                    model_config.current(db, cipher, "document", worker=True)[0]
                    if cipher
                    else model_config.environment("DOCUMENT_LLM")
                )
            positions = None
            if again:
                method = "markdown"
                units = supplied["blocks"]
            else:
                data = files.read(root, job["digest"])
                skip = "content" in supplied or "markdown" in supplied
                pages, units, scanned = pdf.parse(
                    data, -1 if skip else 0, cache=cache, ocr_options=ocr_options, active=active
                )
                method = "ocr" if scanned else "pdf" if data.startswith(b"%PDF-") else "docx"
                if "markdown" in supplied:
                    method = "markdown"
                    parts = supplied["markdown"].replace("\r\n", "\n").split("<!-- page -->")
                    if len(parts) != pages:
                        raise ValueError
                    units = ingestion.edited_blocks(parts, [])
                elif not skip:
                    for i, block in enumerate(units):
                        block["id"] = i
                        block["markdown"] = ingestion.literal(block["text"])
            if "content" in supplied:
                content = ingestion.Content.model_validate(supplied["content"])
                if content.units[-1].page > pages:
                    raise ValueError
                boxes = supplied["boxes"]
                method = "external"
            else:
                proposals: list[tuple[int, int, ingestion.Suggestion]] = []
                if document and document.base_url:
                    if not db.execute(
                        "UPDATE app.imports SET state='suggesting' WHERE id=%s AND attempt=%s AND state='reading'",
                        (key, attempt),
                    ).rowcount:
                        return True
                    baseline = db.execute(
                        "SELECT active_release FROM app.release_baseline"
                    ).fetchone()
                    try:

                        async def analyze() -> None:
                            task = asyncio.create_task(
                                normalize(
                                    endpoints.Chat("DOCUMENT_LLM", document),
                                    cache,
                                    units,
                                    baseline["active_release"] if baseline else None,
                                    proposals,
                                    again,
                                )
                            )
                            while not (await asyncio.wait({task}, timeout=1))[0]:
                                if not active():
                                    task.cancel()
                                    return
                            await task

                        asyncio.run(analyze())
                    except Exception:  # noqa: BLE001 - retain source blocks and completed pages on model failure
                        note = "Chưa lấy đủ đề xuất. Kiểm tra thông tin và liên kết thủ công."
                elif not stale:
                    note = "AI chưa được cấu hình. Bạn có thể điền thông tin thủ công."
                numbers = {
                    r.number
                    for _, _, part in proposals
                    for r in part.relations
                    if r.number and "\x00" not in r.number and len(r.number) <= 500
                }
                targets = (
                    db.execute(
                        "SELECT * FROM app.import_targets WHERE number=ANY(%s) AND document_id<>%s",
                        (list(numbers), job["dossier"] or key),
                    ).fetchall()
                    if numbers
                    else []
                )
                content, boxes, check = ingestion.assemble(units, proposals, targets)
                positions = ingestion.layout(units, boxes, stale)
                if check and not note:
                    note = "Có thông tin chưa khớp nguồn. Kiểm tra các mục và liên kết."
        except (OSError, ValueError, subprocess.SubprocessError):
            db.execute(
                """UPDATE app.imports SET state='failed',note=%s WHERE id=%s AND attempt=%s AND state IN ('reading','suggesting')""",
                (
                    "Không đọc được nguồn. Kiểm tra định dạng, số trang, chất lượng ảnh và bộ nhận dạng chữ.",
                    key,
                    attempt,
                ),
            )
            return True
        with db.transaction():
            db.execute("SELECT pg_advisory_xact_lock(709)")
            if not active():
                return True
            db.execute(
                "SELECT app.finish_import(%s,%s,%s,%s,%s,%s)",
                (
                    key,
                    Jsonb(boxes),
                    Jsonb(content.model_dump(mode="json")),
                    method,
                    note,
                    Jsonb(positions) if positions else None,
                ),
            )
        return True


def serve(dsn: str, root: Path, targets: dict[str, Driver]) -> None:
    with psycopg.connect(dsn, autocommit=True, row_factory=dict_row) as db:
        lock = db.execute("SELECT pg_try_advisory_lock(708) AS ok").fetchone()
        if not lock or not lock["ok"]:
            raise RuntimeError("Worker already running")
        db.execute(
            "UPDATE app.build_jobs SET progress='queued' WHERE state='Draft' AND progress='checking'"
        )
        db.execute("UPDATE app.imports SET state='queued' WHERE state IN ('reading','suggesting')")
        cipher = model_config.cipher()
        while True:
            run_once(dsn, root, manual)
            job = db.execute("""SELECT job_id,state FROM app.build_jobs
                WHERE state IN ('Validated','Planned','Writing','Readback') ORDER BY created_at LIMIT 1""").fetchone()
            if not job:
                if not import_once(dsn, root):
                    sleep(2)
            elif job["state"] == "Readback":
                if not verify_release(dsn, root, manual, job["job_id"], targets):
                    sleep(2)
            else:
                config = (
                    model_config.current(db, cipher, "embedding", worker=True)[0]
                    if cipher
                    else None
                )
                port = endpoints.Embeddings(config)
                if not stage(dsn, root, manual, job["job_id"], targets, port):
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
        with ExitStack() as stack:
            targets = {
                "neo4j-" + color: stack.enter_context(graph_driver(color))
                for color in ("blue", "green")
            }
            try:
                serve(dsn, root, targets)
            except Exception:  # noqa: BLE001 - keep data out of crash logs
                logging.getLogger(__name__).error(
                    "Worker stopped. Check database, graph and file store."
                )
                sys.exit(1)
