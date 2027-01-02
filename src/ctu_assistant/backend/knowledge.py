"""Versioned editorial content. Only the server constructs approved Builder input."""

import base64
import json
import logging
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from time import monotonic
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request
from psycopg.rows import DictRow
from psycopg.types.json import Jsonb

from ctu_assistant import audit, files, ingestion, pdf, registry
from ctu_assistant.ingestion import KINDS, PARTIAL, Content, Input, Package

from . import catalog, identity, releases
from .identity import DB, Bearer, Pool, UserProfile
from .limits import check_ip

router = APIRouter(prefix="/knowledge", dependencies=[Depends(check_ip)])
DOC = "/documents/{document_id}"


class Edit(Input):
    revision: UUID
    content: Content


class MarkdownEdit(Input):
    revision: UUID
    pages: list[str]
    analyze: bool = False


class Restore(Input):
    revision: UUID
    restore: UUID


class Approval(Input):
    revision: UUID
    public: Literal[True]


class Prepare(Input):
    replace_backup: UUID | None = None
    restore: UUID | None = None


@contextmanager
def access(
    request: Request, credentials: Bearer, cleanup: list[str] | None = None
) -> Iterator[tuple[DB, UserProfile, Path]]:
    pool: Pool = request.app.state.pool
    with pool.connection() as db:
        actor = releases.officer(db, request, credentials)
        root = request.app.state.source_root
        if (
            not root
            or not db.execute(
                "SELECT 1 FROM app.build_settings WHERE version='manual-v1'"
            ).fetchone()
        ):
            raise HTTPException(503, "Cần bật chế độ AI và kho tài liệu.")
        yield db, actor, root
        identity.guard_write(db, actor.id, actor.login_session_id)
        if cleanup:
            # Release files only after deletion commits, serialized against a new upload.
            db.commit()
            db.execute("SELECT pg_advisory_xact_lock(709)")
            # CLI snapshots have no snapshot_revisions but can share a source with a draft.
            candidates = set(cleanup)
            for row in db.execute("""SELECT snapshot_hash FROM app.data_snapshots s
                WHERE NOT EXISTS (SELECT FROM app.snapshot_revisions r WHERE r.snapshot_id=s.snapshot_id)"""):
                try:
                    records = json.loads(files.read(root, row["snapshot_hash"]))
                    candidates.difference_update(item["source_hash"] for item in records)
                except (OSError, ValueError, KeyError, TypeError):
                    logging.getLogger("ctu.requests").warning(
                        "Cannot verify snapshot references, retaining draft files"
                    )
                    return
            for digest in candidates:
                if (
                    digest
                    and not db.execute(
                        """SELECT 1 FROM app.documents WHERE pdf_hash=%(hash)s
                    UNION ALL SELECT 1 FROM app.imports WHERE digest=%(hash)s
                    UNION ALL SELECT 1 FROM app.approvals WHERE record->>'source_hash'=%(hash)s
                    UNION ALL SELECT 1 FROM app.data_snapshots WHERE snapshot_hash=%(hash)s""",
                        {"hash": digest},
                    ).fetchone()
                ):
                    files.discard(root, digest)


@router.delete("/organization/{code}", operation_id="removeOrganization")
def remove_unit(request: Request, credentials: Bearer, code: catalog.Code, version: int) -> None:
    with access(request, credentials) as (db, actor, _):
        if actor.role != "ADMIN":
            raise HTTPException(403, "Chỉ ADMIN được xóa đơn vị.")
        db.execute("SELECT pg_advisory_xact_lock(709)")
        unit = catalog.directory(db).get(code)
        if not unit or unit.version != version:
            raise HTTPException(409, "Danh bạ đã thay đổi. Hãy tải lại.")
        if db.execute(
            """SELECT 1 FROM app.organizations WHERE data->>'parent'=%(code)s OR data->>'successor'=%(code)s
            UNION ALL SELECT 1 FROM app.dossiers WHERE data->>'owner'=%(code)s OR data->>'issued_by'=%(code)s OR data->'applies' ? %(code)s
            UNION ALL SELECT 1 FROM app.revisions WHERE content->>'issued_by'=%(code)s OR content->'applies' ? %(code)s""",
            {"code": code},
        ).fetchone():
            raise HTTPException(
                409, "Đơn vị còn liên kết hoặc lịch sử. Hãy ngừng hoạt động để giữ đối chiếu."
            )
        db.execute("DELETE FROM app.organizations WHERE code=%s", (code,))


@router.delete("/dossiers/{key}", operation_id="discardDraft")
def discard(
    request: Request, credentials: Bearer, key: UUID, version: int, revision: UUID | None = None
) -> None:
    cleanup: list[str] = []
    with access(request, credentials, cleanup) as (db, _, _):
        db.execute("SELECT pg_advisory_xact_lock(709)")
        row = db.execute(
            """SELECT (SELECT version FROM app.catalog WHERE id=%(id)s) AS version,
            (SELECT id FROM app.revisions WHERE document_id=%(id)s ORDER BY sequence DESC LIMIT 1) AS revision""",
            {"id": key},
        ).fetchone()
        if (
            not row
            or not (row["version"] or row["revision"])
            or (row["version"] or 0) != version
            or row["revision"] != revision
        ):
            raise HTTPException(409, "Hồ sơ đã thay đổi. Hãy tải lại.")
        if db.execute(
            """SELECT 1 FROM app.snapshot_revisions s JOIN app.revisions r ON r.id=s.revision WHERE r.document_id=%(id)s
            UNION ALL SELECT 1 FROM app.imports WHERE coalesce(dossier,id)=%(id)s AND state NOT IN ('ready','failed')
            UNION ALL SELECT 1 FROM app.catalog WHERE data->'links' @> %(target)s
            UNION ALL SELECT 1 FROM app.approvals a JOIN app.revisions r ON r.id=a.revision
            WHERE r.document_id<>%(id)s AND r.content->'relations' @> %(target)s
            UNION ALL SELECT 1 FROM (SELECT DISTINCT ON(document_id) content FROM app.revisions ORDER BY document_id,sequence DESC) r
            WHERE content->'relations' @> %(target)s""",
            {"id": key, "target": Jsonb([{"target": str(key)}])},
        ).fetchone():
            raise HTTPException(
                409,
                "Tài liệu nằm trong bản dựng, đang xử lý hoặc được dẫn chiếu. Kiểm tra liên kết hoặc ngừng sử dụng.",
            )
        cleanup.extend(
            r["digest"] for r in db.execute("SELECT app.discard_draft(%s) AS digest", (key,))
        )


@router.post("/imports/{job}/cancel", operation_id="cancelImport")
def cancel_import(request: Request, credentials: Bearer, job: UUID) -> None:
    cleanup: list[str] = []
    with access(request, credentials, cleanup) as (db, _, _):
        db.execute("SELECT pg_advisory_xact_lock(709)")
        if db.execute(
            """UPDATE app.imports SET state='ready',supplied=NULL,note=NULL
            WHERE id=%s AND state<>'ready' AND EXISTS(SELECT 1 FROM app.documents WHERE id=%s)""",
            (job, job),
        ).rowcount:
            return
        gone = db.execute(
            "DELETE FROM app.imports WHERE id=%s AND state<>'ready' RETURNING digest", (job,)
        ).fetchone()
        if not gone:
            raise HTTPException(409, "Tác vụ đã kết thúc. Hãy kiểm tra bản mới nhất.")
        cleanup.append(gone["digest"])


@router.post("/organization", operation_id="saveOrganization")
def save_organization(request: Request, credentials: Bearer, body: catalog.Organization) -> None:
    with access(request, credentials) as (db, actor, _):
        if actor.role != "ADMIN":
            raise HTTPException(403, "Chỉ ADMIN được quản lý đơn vị.")
        catalog.organize(db, actor.id, body)


@router.post("/dossier", operation_id="saveDossier")
def save_dossier(request: Request, credentials: Bearer, body: catalog.Dossier) -> UUID:
    with access(request, credentials) as (db, actor, _):
        catalog.save(db, actor.id, body)
        return body.id


@router.post("/move", operation_id="moveDossiers")
def move_dossiers(request: Request, credentials: Bearer, body: catalog.Move) -> list[UUID]:
    with access(request, credentials) as (db, actor, _):
        return catalog.move(db, actor.id, body)


@router.get("/dossiers/{key}", operation_id="getDossier")
def get_dossier(request: Request, credentials: Bearer, key: UUID) -> dict[str, Any]:
    with access(request, credentials) as (db, _, _):
        return catalog.detail(db, key)


def document(db: DB, key: UUID, revision: UUID | None = None) -> DictRow:
    row = db.execute(
        """
        SELECT r.document_id AS id,d.id AS source_id,d.pdf_hash,r.id AS revision,r.sequence,r.content,a.revision IS NOT NULL AS approved,
               coalesce(r.layout->'boxes',d.boxes) AS boxes,r.layout,d.method,i.note,i.state
        FROM app.documents d JOIN app.revisions r ON d.id=coalesce(r.source_id,r.document_id)
        LEFT JOIN app.imports i ON i.id=d.id
        LEFT JOIN app.approvals a ON a.revision=r.id
        WHERE r.document_id=%s AND (%s::uuid IS NULL OR r.id=%s)
        ORDER BY r.sequence DESC LIMIT 1""",
        (key, revision, revision),
    ).fetchone()
    if not row:
        raise HTTPException(404, "Không tìm thấy phiên bản.")
    saved = row.pop("layout")
    row["blocks"] = ingestion.unpack(row["content"], row["boxes"], saved)
    row["stale"] = bool(saved and saved["stale"])
    if row["stale"] and row["state"] != "failed":
        row["note"] = None
    row["history"] = db.execute(
        """
        SELECT r.id AS revision,r.sequence,r.created_at,a.reviewed_at
        FROM app.revisions r LEFT JOIN app.approvals a ON r.id=a.revision
        WHERE r.document_id=%s ORDER BY sequence DESC""",
        (key,),
    ).fetchall()
    return row


@router.post("/upload", operation_id="uploadDocument", status_code=202)
def upload(
    request: Request,
    credentials: Bearer,
    data: Annotated[bytes, Body(media_type="application/octet-stream")],
    name: str = "Tài liệu",
    auto: bool = True,
    dossier: UUID | None = None,
    owner: catalog.Code | None = None,
    revision: UUID | None = None,
) -> dict[str, Any]:
    cleanup: list[str] = []
    with access(request, credentials, cleanup) as (db, actor, root):
        db.execute("SELECT pg_advisory_xact_lock(709)")
        if owner and (dossier or revision):
            raise HTTPException(422, "Chuyển đơn vị quản lý trong hồ sơ.")
        if dossier:
            if (
                revision
                or not db.execute(
                    """SELECT 1 FROM app.catalog WHERE id=%s UNION ALL
                    SELECT 1 FROM app.revisions WHERE document_id=%s""",
                    (dossier, dossier),
                ).fetchone()
            ):
                raise HTTPException(422, "Không tìm thấy hồ sơ.")
            if db.execute(
                """SELECT 1 FROM app.imports WHERE coalesce(dossier,id)=%s
                          AND state NOT IN ('ready','failed')""",
                (dossier,),
            ).fetchone():
                raise HTTPException(409, "Hồ sơ đang nhận tệp.")
        supplied = None if auto else Jsonb({"auto": False})
        package = None
        # JSON packages include a base64 original plus the editorial content.
        if len(data) > 32_000_000:
            raise HTTPException(413, "Gói bản trích vượt quá 32 MB.")
        if not data or not 0 < len(name) <= 255 or not name.isprintable():
            raise HTTPException(422, "Kiểm tra tên và dung lượng tệp.")
        if data.removeprefix(b"\xef\xbb\xbf").lstrip().startswith(b"{"):
            try:
                raw = json.loads(data, object_pairs_hook=files.unique_fields)
                source: ingestion.Source
                if "markdown" in raw:
                    source = ingestion.MarkdownSource.model_validate(raw)
                    supplied = Jsonb({"markdown": source.markdown, "auto": auto})
                else:
                    package = Package.model_validate(raw)
                    source = package
                    for link in package.content.relations:
                        link.confirmed = False
                        link.replaces_text = False
                        link.target_revision = None
                    supplied = Jsonb(package.model_dump(mode="json", exclude={"source", "sha256"}))
                data = base64.b64decode(source.source, validate=True)
                if sha256(data).hexdigest() != source.sha256:
                    raise ValueError
            except (ValueError, RecursionError) as exc:
                raise HTTPException(422, "Bản trích không hợp lệ hoặc không khớp tệp gốc.") from exc
        if len(data) > pdf.MAX_SOURCE_BYTES:
            raise HTTPException(413, "Tệp gốc vượt quá 20 MB.")
        if not data.startswith((b"%PDF-", b"PK", b"\x89PNG", b"\xff\xd8\xff")):
            raise HTTPException(422, "Chọn PDF, DOCX, ảnh PNG/JPEG hoặc gói bản trích có tệp gốc.")
        digest = sha256(data).hexdigest()
        existing = db.execute(
            "SELECT coalesce(i.dossier,d.id) AS id FROM app.documents d LEFT JOIN app.imports i ON i.id=d.id WHERE pdf_hash=%s",
            (digest,),
        ).fetchone()
        if revision:
            original = document(db, existing["id"], revision) if existing else None
            if (
                not package
                or not existing
                or not original
                or original["pdf_hash"] != digest
                or package.model_dump(mode="json")["boxes"] != original["boxes"]
            ):
                raise HTTPException(422, "Bản trích phải khớp tệp gốc và vị trí các mục đã lưu.")
            return revise(
                db,
                actor,
                request,
                existing["id"],
                Edit(revision=revision, content=package.content),
                imported=True,
            )
        if existing:
            raise HTTPException(409, "Tệp đã có trong kho. Mở tài liệu để sửa.")
        if dossier and (
            failed := db.execute(
                """SELECT digest FROM app.imports i
                WHERE id=%s AND state='failed' AND digest<>%s
                AND NOT EXISTS (SELECT 1 FROM app.documents WHERE id=i.id)""",
                (dossier, digest),
            ).fetchone()
        ):
            cleanup.append(failed["digest"])
            if db.execute("SELECT 1 FROM app.imports WHERE digest=%s", (digest,)).fetchone():
                raise HTTPException(409, "Tệp đã có trong danh sách.")
            db.execute(
                """UPDATE app.imports SET digest=%s,name=%s,supplied=%s,author=%s,
                    state='queued',note=NULL WHERE id=%s""",
                (digest, name, supplied, actor.id, dossier),
            )
            files.store(root, data)
            audit.record(
                db, request.state.request_id, actor.id, "upload_document", "success", target=dossier
            )
            return {"id": dossier}
        row = db.execute(
            """INSERT INTO app.imports(id,digest,name,author,supplied,dossier)
            VALUES (CASE WHEN EXISTS(SELECT 1 FROM app.documents WHERE id=%s) THEN gen_random_uuid()
                    ELSE coalesce(%s,gen_random_uuid()) END,%s,%s,%s,%s,%s)
            ON CONFLICT (digest) DO UPDATE SET state='queued',note=NULL,supplied=excluded.supplied,
                name=excluded.name,author=excluded.author
            WHERE app.imports.state='failed' AND app.imports.dossier IS NOT DISTINCT FROM excluded.dossier
                AND app.imports.supplied IS DISTINCT FROM excluded.supplied
            RETURNING id""",
            (dossier, dossier, digest, name, actor.id, supplied, dossier),
        ).fetchone()
        if not row:
            raise HTTPException(409, "Tệp đã có trong danh sách.")
        if owner:
            catalog.save(db, actor.id, catalog.Dossier(id=row["id"], owner=owner, title=name))
        files.store(root, data)
        audit.record(
            db, request.state.request_id, actor.id, "upload_document", "success", target=row["id"]
        )
        return row


@router.post("/imports/{job}/retry", operation_id="retryImport")
def retry(request: Request, credentials: Bearer, job: UUID) -> None:
    with access(request, credentials) as (db, _, _root):
        db.execute("SELECT pg_advisory_xact_lock(709)")
        if not db.execute(
            """UPDATE app.imports i SET state='queued',note=NULL WHERE id=%s AND state='failed'
            AND NOT EXISTS(SELECT 1 FROM app.imports other WHERE other.dossier=coalesce(i.dossier,i.id)
                           AND other.state NOT IN ('ready','failed'))""",
            (job,),
        ).rowcount:
            raise HTTPException(409, "Tệp này không cần thử lại.")


@router.get(DOC + "/export", operation_id="exportDocument")
def export(request: Request, credentials: Bearer, document_id: UUID, revision: UUID) -> Package:
    with access(request, credentials) as (db, _, root):
        doc = document(db, document_id, revision)
        if doc["stale"]:
            raise HTTPException(409, "Phân tích lại trước khi xuất bản trích.")
        try:
            data = files.read(root, doc["pdf_hash"])
        except (ValueError, OSError) as exc:
            raise HTTPException(503, "Không đối chiếu được tệp gốc.") from exc
        return Package(
            content=doc["content"],
            boxes=doc["boxes"],
            sha256=doc["pdf_hash"],
            source=base64.b64encode(data).decode(),
        )


@router.get(DOC, operation_id="getDocument")
def get_document(
    request: Request, credentials: Bearer, document_id: UUID, revision: UUID | None = None
) -> dict[str, Any]:
    with access(request, credentials) as (db, _, _root):
        return document(db, document_id, revision)


@router.get(DOC + "/pages/{page}", operation_id="documentPage")
def page_image(
    request: Request,
    credentials: Bearer,
    document_id: UUID,
    page: int,
    revision: UUID | None = None,
) -> str:
    with access(request, credentials) as (db, _, root):
        row = db.execute(
            """SELECT pdf_hash FROM app.revisions r JOIN app.documents d ON d.id=coalesce(r.source_id,r.document_id)
             WHERE document_id=%s AND (%s::uuid IS NULL OR r.id=%s) ORDER BY sequence DESC LIMIT 1""",
            (document_id, revision, revision),
        ).fetchone()
        if not row or page < 1:
            raise HTTPException(404, "Không tìm thấy trang.")
        try:
            return str(pdf.parse(files.read(root, row["pdf_hash"]), page))
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            raise HTTPException(422, "Không mở được trang gốc.") from exc


@router.post("/documents/preview", operation_id="previewMarkdown")
def preview(
    request: Request, credentials: Bearer, body: Annotated[str, Body(max_length=400_000)]
) -> str:
    with access(request, credentials):
        return str(ingestion.markdown.render(body))


@router.post(DOC, operation_id="editDocument")
def edit(
    request: Request, credentials: Bearer, document_id: UUID, body: Edit | MarkdownEdit | Restore
) -> dict[str, Any]:
    with access(request, credentials) as (db, actor, _):
        return revise(db, actor, request, document_id, body)


def revise(
    db: DB,
    actor: UserProfile,
    request: Request,
    document_id: UUID,
    body: Edit | MarkdownEdit | Restore,
    *,
    imported: bool = False,
) -> dict[str, Any]:
    db.execute("SELECT pg_advisory_xact_lock(709)")
    old = document(db, document_id)
    if old["revision"] != body.revision:
        raise HTTPException(409, "Đã có bản sửa mới hơn. Hãy tải lại.")
    if (
        old["state"] in ("queued", "reading", "suggesting")
        or db.execute(
            "SELECT 1 FROM app.imports WHERE dossier=%s AND state NOT IN ('ready','failed')",
            (document_id,),
        ).fetchone()
    ):
        raise HTTPException(409, "Đang phân tích bản này. Vui lòng đợi.")
    source_id = old["source_id"]
    blocks = old["blocks"]
    boxes = old["boxes"]
    stale = old["stale"]
    analyze = isinstance(body, MarkdownEdit) and body.analyze
    if isinstance(body, MarkdownEdit):
        try:
            if len(body.pages) != blocks[-1]["page"]:
                raise ValueError
            blocks = ingestion.edited_blocks(body.pages, blocks)
            content, boxes, _ = ingestion.assemble(blocks, [], [])
        except ValueError as exc:
            raise HTTPException(
                422, "Kiểm tra số trang, đoạn trống, số cột của bảng và độ dài Markdown."
            ) from exc
        stale = True
        if blocks == old["blocks"] and not analyze:
            return old
    elif isinstance(body, Restore):
        restored = document(db, document_id, body.restore)
        source_id = restored["source_id"]
        content = Content.model_validate(restored["content"])
        blocks, boxes, stale = restored["blocks"], restored["boxes"], restored["stale"]
        for link in content.relations:
            link.confirmed = False
    else:
        content = body.content
        if stale:
            raise HTTPException(409, "Cần phân tích lại Markdown.")
        units = old["content"]["units"]
        if [u.page for u in content.units] != [u["page"] for u in units]:
            raise HTTPException(422, "Không thể thay vị trí nguồn.")
        if any(link.target == document_id for link in content.relations):
            raise HTTPException(422, "Kiểm tra tên mục, nội dung và văn bản liên quan.")
        if old["content"] == content.model_dump(mode="json"):
            return old
        if any(u.text != v["text"] for u, v in zip(content.units, units, strict=True)):
            if not imported:
                raise HTTPException(422, "Hãy sửa nội dung trong Markdown và phân tích lại.")
            blocks = ingestion.unpack(content.model_dump(), boxes, None)
            for link in content.relations:
                link.confirmed = False
    sequence = old["sequence"]
    if not (analyze and old["stale"] and blocks == old["blocks"]):
        sequence += 1
        db.execute(
            """INSERT INTO app.revisions(document_id,sequence,author,content,layout,source_id)
            VALUES (%s,%s,%s,%s,%s,%s)""",
            (
                document_id,
                sequence,
                actor.id,
                Jsonb(content.model_dump(mode="json")),
                Jsonb(ingestion.layout(blocks, boxes, stale)),
                source_id,
            ),
        )
    if analyze:
        db.execute(
            """INSERT INTO app.imports(id,digest,name,author,supplied)
            SELECT d.id,d.pdf_hash,'Tài liệu',%s,jsonb_build_object('revision',r.id,'blocks',%s::jsonb)
            FROM app.documents d JOIN app.revisions r ON coalesce(r.source_id,r.document_id)=d.id
            WHERE r.document_id=%s AND r.sequence=%s
            ON CONFLICT(id) DO UPDATE SET state='queued',note=NULL,supplied=excluded.supplied,author=excluded.author""",
            (actor.id, Jsonb(blocks), document_id, sequence),
        )
    result = document(db, document_id)
    audit.record(
        db,
        request.state.request_id,
        actor.id,
        "edit_document",
        "success",
        target=result["revision"],
    )
    return result


def record(root: Path, key: UUID, content: Content) -> dict[str, Any]:
    start = content.effective_from
    if not (content.number and content.title and content.issuer and content.issued and start):
        raise HTTPException(422, "Điền đủ thông tin và ngày hiệu lực trước khi duyệt.")
    if content.effective_to and content.effective_to <= start:
        raise HTTPException(422, "Ngày hết hiệu lực phải sau ngày bắt đầu.")
    pages = [bytearray() for _ in range(content.units[-1].page)]
    units = []
    parents: dict[int, str] = {}
    held = set()
    for i, section in enumerate(content.units):
        page = pages[section.page - 1]
        item = section.model_dump(exclude={"held"})
        item.update(key=str(i), offset=len(page))
        parts = section.location.rsplit(maxsplit=1)
        if len(parts) == 2 and (name := parts[0].capitalize()) in KINDS:
            level = list(KINDS).index(name)
            if name == "Phụ lục":
                parents.clear()
            parents = {n: k for n, k in parents.items() if n < level}
            item.update(
                kind=KINDS[name], number=parts[1], parent=parents.get(max(parents, default=-1))
            )
            parents[level] = str(i)
        if section.held or item.get("parent") in held:
            held.add(str(i))
        else:
            page.extend(section.text.encode() + b"\n")
        units.append(item)
    links = []
    for link in content.relations:
        if str(link.source) in held:
            continue
        if link.target == key or not link.confirmed:
            raise HTTPException(422, "Đối chiếu và xác nhận từng liên kết trước khi duyệt.")
        if link.label in PARTIAL:
            if link.target_unit is None or not link.target_revision:
                raise HTTPException(422, "Chọn điều khoản đã duyệt cần cập nhật.")
            if link.label != "Bãi bỏ một phần" and link.replaces_text:
                item = units[link.source]
                if "amends" in item or any(u.get("parent") == item["key"] for u in units):
                    raise HTTPException(
                        422, "Chọn một mục chứa trọn nội dung mới, không có mục con."
                    )
                item.pop("parent", None)
                item["amends"] = {
                    "document": str(link.target),
                    "unit": str(link.target_unit),
                    "effect": "AMEND" if link.label == "Sửa đổi" else "SUPPLEMENT",
                    "verified": True,
                }
                continue
        links.append(
            {
                "source": str(link.source),
                "source_label": link.label,
                "target": str(link.target),
                "verified": True,
                "effective_from": start.isoformat()
                if link.label in PARTIAL | {"Thay thế", "Bãi bỏ", "Hết hiệu lực"}
                else None,
                "unit": str(link.target_unit) if link.label in PARTIAL else None,
                "content_verified": link.label in PARTIAL,
            }
        )
    units = [u for u in units if u["key"] not in held]
    if not units:
        raise HTTPException(422, "Cần ít nhất một mục đã đối chiếu.")
    return dict(
        **content.model_dump(
            mode="json",
            include={"number", "title", "issuer", "issued", "effective_from", "effective_to"},
        ),
        key=str(key),
        kind=content.category or "Document",
        method="manual",
        distribution="all",
        approved=True,
        publish_metadata=True,
        units=units,
        relations=links,
        source_hash=files.store(root, b"\f".join(pages)),
    )


def affected_unit(target: DictRow, key: str, day: str) -> DictRow | None:
    if target["effective_from"] >= day or (
        target.get("effective_to") and target["effective_to"] <= day
    ):
        return None
    if any(u.get("parent") == key for u in target["units"]):
        return None
    return next((u for u in target["units"] if u["key"] == key and not u.get("amends")), None)


@router.post(DOC + "/approve", operation_id="approveDocument")
def approve(
    request: Request, credentials: Bearer, document_id: UUID, body: Approval
) -> dict[str, Any]:
    with access(request, credentials) as (db, actor, root):
        db.execute("SELECT pg_advisory_xact_lock(709)")
        row = document(db, document_id)
        if body.revision != row["revision"] or row["approved"]:
            raise HTTPException(409, "Bản này đã duyệt hoặc đã có thay đổi. Hãy tải lại.")
        if row["stale"]:
            raise HTTPException(409, "Markdown đã thay đổi. Phân tích lại trước khi duyệt.")
        content = Content.model_validate(row["content"])
        data = record(root, document_id, content)
        catalog.apply_scope(db, content, data)
        by_key = {u["key"]: u for u in data["units"]}
        for link in content.relations:
            if str(link.source) not in by_key:
                continue
            target = db.execute(
                """SELECT r.id,a.record FROM app.revisions r JOIN app.approvals a
                ON a.revision=r.id WHERE r.document_id=%s ORDER BY sequence DESC LIMIT 1""",
                (link.target,),
            ).fetchone()
            if link.label not in PARTIAL:
                if not target:
                    raise HTTPException(409, "Duyệt văn bản đích trước khi xác nhận liên kết.")
                if (
                    link.label in ("Bãi bỏ", "Thay thế", "Hết hiệu lực")
                    and target["record"]["effective_from"] >= data["effective_from"]
                ):
                    raise HTTPException(422, "Văn bản mới phải có hiệu lực sau văn bản cũ.")
                continue
            if not target or target["id"] != link.target_revision:
                raise HTTPException(
                    409, "Văn bản đích chưa duyệt hoặc đã thay đổi. Hãy đối chiếu lại."
                )
            old = affected_unit(target["record"], str(link.target_unit), data["effective_from"])
            if not old:
                raise HTTPException(422, "Chọn mục cuối cùng còn hiệu lực, không có mục con.")
            if link.label != "Bãi bỏ một phần" and link.replaces_text:
                item = by_key[str(link.source)]
                item.update(location=old["location"], number=old.get("number"))
        if db.execute(
            """SELECT 1 FROM app.approvals a JOIN app.revisions r ON a.revision=r.id
            WHERE r.document_id<>%s AND lower(a.record->>'number')=lower(%s)
            AND lower(a.record->>'issuer')=lower(%s) AND left(a.record->>'issued',4)=left(%s,4)
            AND coalesce(a.record->>'classification','legal')=%s
            AND (%s='legal' OR lower(a.record->>'title')=lower(%s))""",
            (
                document_id,
                data["number"],
                data["issuer"],
                data["issued"],
                content.classification,
                content.classification,
                data["title"],
            ),
        ).fetchone():
            raise HTTPException(
                409, "Văn bản cùng số hiệu, cơ quan và năm ban hành đã có trong kho."
            )
        db.execute(
            "INSERT INTO app.approvals(revision,reviewer,record) VALUES(%s,%s,%s)",
            (body.revision, actor.id, Jsonb(data)),
        )
        audit.record(
            db,
            request.state.request_id,
            actor.id,
            "approve_document",
            "success",
            target=body.revision,
        )
        return document(db, document_id)


@router.get("/schema", operation_id="knowledgeSchema")
def schema(request: Request, credentials: Bearer) -> dict[str, Any]:
    with access(request, credentials):
        return {
            **request.app.state.graph_schema,
            "proposal": ingestion.schema(),
            "content": Content.model_json_schema(),
            "sections": KINDS,
        }


@router.get("/graph/{release}", operation_id="knowledgeGraph")
def graph(
    request: Request,
    credentials: Bearer,
    release: UUID,
    document: UUID | None = None,
    simple: bool = True,
    q: Annotated[str, Query(max_length=160)] = "",
    label: Annotated[str, Query(max_length=50)] = "",
    kind: Annotated[str, Query(max_length=50)] = "",
    focus: Annotated[str, Query(pattern="^[0-9a-f]{64}$")] | None = None,
    skip: Annotated[int, Query(ge=0, le=1000000)] = 0,
    offset: Annotated[int, Query(ge=0, le=1000000)] = 0,
) -> dict[str, Any]:
    with access(request, credentials) as (db, _, _root):
        schema = request.app.state.graph_schema
        if (label and label not in schema["nodes"]) or (kind and kind not in schema["links"]):
            raise HTTPException(422, "Loại nút hoặc quan hệ không hợp lệ.")
        # Only query a verified target. Recheck its assignment after acquiring the worker lock.
        locked = db.execute(
            """SELECT pg_try_advisory_xact_lock_shared(707,hashtext(target)) AS ok
               FROM app.build_jobs WHERE release_id=%s AND state IN ('Active','Verified','Approved')""",
            (release,),
        ).fetchone()
        row = db.execute(
            """SELECT j.snapshot_id,t.database_id,j.target FROM app.build_jobs j
            JOIN app.graph_targets t USING(job_id,target) WHERE j.release_id=%s
            AND j.state IN ('Active','Verified','Approved')""",
            (release,),
        ).fetchone()
        if not locked or not locked["ok"] or not row:
            raise HTTPException(404, "Bản này chưa kiểm chứng hoặc không còn trên đồ thị.")
        file = ""
        if document:
            selected = db.execute(
                """SELECT a.record->>'source_hash' AS file
                FROM app.snapshot_revisions s JOIN app.approvals a USING(revision)
                JOIN app.revisions r ON r.id=s.revision WHERE s.snapshot_id=%s AND r.document_id=%s""",
                (row["snapshot_id"], document),
            ).fetchone()
            if not selected:
                raise HTTPException(404, "Tài liệu không có trong bản này.")
            file = selected["file"]
        started = monotonic()
        try:
            view: dict[str, Any] = request.app.state.browse(
                row["target"],
                row["database_id"],
                release=str(release),
                file=file,
                simple=simple,
                q=q.strip(),
                label=label,
                kind=kind,
                focus=focus,
                skip=skip,
                offset=offset,
            )
        except ValueError as exc:
            logging.getLogger("ctu.requests").warning(
                json.dumps(
                    {
                        "request_id": request.state.request_id,
                        "event": "graph_read_failed",
                        "cause": type(exc.__cause__ or exc).__name__,
                        "elapsed_ms": round((monotonic() - started) * 1000),
                    }
                )
            )
            raise HTTPException(
                503, "Chưa đọc được đồ thị. Kiểm tra kết nối Neo4j và thử lại."
            ) from None
        origin = view.pop("origin", None)
        if origin and origin[0]:
            view["source"] = db.execute(
                """
                SELECT r.document_id, s.revision, a.record->>'number' AS number,
                       (u->>'key')::int AS unit, (u->>'page')::int AS page
                FROM app.snapshot_revisions s JOIN app.approvals a USING(revision)
                JOIN app.revisions r ON r.id=s.revision
                CROSS JOIN LATERAL jsonb_array_elements(a.record->'units') u
                WHERE s.snapshot_id=%s AND a.record->>'source_hash'=%s
                AND (%s::int IS NULL OR ((u->>'page')::int=%s AND (u->>'offset')::int=%s))
                ORDER BY r.document_id=%s DESC,(u->>'key')::int LIMIT 1""",
                (row["snapshot_id"], origin[0], origin[1], origin[1], origin[2], document),
            ).fetchone()
        return view


REVISION_MAP = """(SELECT jsonb_object_agg(r.document_id,jsonb_build_object(
              'id',r.id,'title',r.content->>'title','number',r.content->>'number','sequence',r.sequence)) FROM app.snapshot_revisions s
             JOIN app.revisions r ON r.id=s.revision WHERE s.snapshot_id=j.snapshot_id)"""


@router.get("/releases/{release}/revisions", operation_id="releaseRevisions")
def release_revisions(request: Request, credentials: Bearer, release: UUID) -> dict[str, Any]:
    with access(request, credentials) as (db, _, _root):
        row = db.execute(
            f"SELECT {REVISION_MAP} AS revisions FROM app.build_jobs j WHERE release_id=%s",
            (release,),
        ).fetchone()
        if not row:
            raise HTTPException(404, "Không tìm thấy bản dựng.")
        return row["revisions"] or {}


@router.get("/progress", operation_id="knowledgeProgress")
def progress(request: Request, credentials: Bearer) -> dict[str, dict[UUID, str]]:
    with access(request, credentials) as (db, _, _root):
        jobs = db.execute("""SELECT release_id,state FROM app.build_jobs
            WHERE state IN ('Draft','Validated','Planned','Writing','Readback')""")
        imports = db.execute(
            "SELECT id,dossier,state FROM app.imports WHERE state NOT IN ('ready','failed')"
        )
        return {
            "jobs": {row["release_id"]: row["state"] for row in jobs},
            "imports": {
                key: row["state"] for row in imports for key in (row["id"], row["dossier"]) if key
            },
        }


@router.get("", operation_id="knowledgeLibrary")
def library(request: Request, credentials: Bearer) -> dict[str, Any]:
    with access(request, credentials) as (db, _, _root):
        docs = db.execute("""
            SELECT r.document_id AS id,r.id AS revision,
            r.content->>'title' AS title,r.content->>'number' AS number,r.content->>'issuer' AS issuer,
            r.content->>'issued' AS issued,r.content->>'classification' AS kind,
            nullif(r.content->>'issued_by','') AS issued_by,r.content->'applies' AS applies,r.content->'university_wide' AS university_wide,
            EXISTS (SELECT 1 FROM app.snapshot_revisions sr JOIN app.revisions h ON sr.revision=h.id
              WHERE h.document_id=r.document_id) AS pinned,
            r.sequence,r.created_at,a.reviewed_at,active.revision AS published,
            (r.layout->>'stale')::boolean AS stale,
            r.content->'units' @> '[{"held":true}]'::jsonb AS held,
            (SELECT name FROM app.imports WHERE id=coalesce(r.source_id,r.document_id)) AS filename,
            approved.id AS accepted, approved.sequence AS accepted_sequence,
            (SELECT max(e.sequence) FROM app.revisions e WHERE e.document_id=r.document_id
             AND e.layout @> '{"stale":true}') AS markdown_edit
            FROM (SELECT DISTINCT ON (document_id) * FROM app.revisions
                  ORDER BY document_id,sequence DESC) r
            LEFT JOIN app.approvals a ON r.id=a.revision
            LEFT JOIN LATERAL (SELECT ar.id,ar.sequence FROM app.revisions ar JOIN app.approvals aa ON aa.revision=ar.id
                WHERE ar.document_id=r.document_id ORDER BY ar.sequence DESC LIMIT 1) approved ON true
            LEFT JOIN (SELECT pr.document_id,s.revision FROM app.snapshot_revisions s
              JOIN app.revisions pr ON pr.id=s.revision JOIN app.build_jobs j USING(snapshot_id)
              WHERE j.state='Active') active ON active.document_id=r.document_id
            ORDER BY r.document_id,r.sequence DESC""").fetchall()
        jobs = db.execute(f"""
            SELECT j.release_id,j.created_at,j.state,t.job_id IS NOT NULL AS available,
            j.embedding IS DISTINCT FROM (SELECT embedding FROM app.build_settings) AS incompatible,
            j.staging->'diff'->>'base_release_id' AS base,
            EXISTS(SELECT 1 FROM app.build_jobs past WHERE past.snapshot_id=j.snapshot_id
                AND past.state='Retired') AS restoring,
            j.report->'errors' AS errors, j.progress,
            j.staging->'nodes' AS nodes, j.staging->'edges' AS edges,
            j.staging->'embedded' AS embedded, j.staging->'reused' AS reused,
            j.staging->>'failed_step' AS failed_step,
            CASE WHEN j.state='Active' OR
                (t.job_id IS NOT NULL AND j.state IN ('Verified','Approved'))
                THEN {REVISION_MAP} END AS revisions
            FROM app.build_jobs j LEFT JOIN app.graph_targets t USING(job_id,target)
            ORDER BY j.created_at DESC""").fetchall()
        imports = db.execute("""SELECT id,name,state,note,dossier FROM app.imports
            WHERE state<>'ready' ORDER BY (state='failed') DESC,created_at""").fetchall()
        return {
            "documents": docs,
            "jobs": jobs,
            "imports": imports,
            "organizations": list(catalog.directory(db).values()),
            "dossiers": catalog.inventory(db),
        }


@router.post("/prepare", status_code=202, operation_id="prepareKnowledge")
def prepare(request: Request, credentials: Bearer, body: Prepare) -> registry.BuildJob:
    with access(request, credentials) as (db, actor, root):
        db.execute("SELECT pg_advisory_xact_lock(709)")
        db.execute("SELECT app.hold_pointer()")
        if body.restore:
            retired = db.execute(
                "SELECT snapshot_id FROM app.build_jobs WHERE release_id=%s AND state='Retired'",
                (body.restore,),
            ).fetchone()
            if not retired:
                raise HTTPException(409, "Không tìm thấy bản đã phát hành để dựng lại.")
            snapshot = retired["snapshot_id"]
        else:
            releases.require_current(db)
            withdrawn = {
                str(r["id"])
                for r in db.execute(
                    """SELECT id FROM app.catalog WHERE data @> '{"withdrawn":true}'"""
                )
            }
            rows = db.execute("""
                SELECT DISTINCT ON (r.document_id) r.document_id,r.id,a.record,r.content->'relations' AS links
                FROM app.revisions r JOIN app.approvals a ON a.revision=r.id
                ORDER BY r.document_id,r.sequence DESC""").fetchall()
            rows = [r for r in rows if str(r["document_id"]) not in withdrawn]
            records = {str(row["document_id"]): row["record"] for row in rows}
            active = db.execute(
                "SELECT snapshot_hash FROM app.build_jobs WHERE state='Active'"
            ).fetchone()
            if active:
                for saved in json.loads(files.read(root, active["snapshot_hash"])):
                    if saved["key"] not in withdrawn:
                        records.setdefault(saved["key"], saved)
            if not records:
                raise HTTPException(409, "Chưa có nội dung đã duyệt.")
            attachments: dict[str, str] = {}
            changes = set()
            latest = {str(row["document_id"]): str(row["id"]) for row in rows}
            for row in rows:
                doc = row["record"]
                sources = {u["key"] for u in doc["units"]}
                for ref in row["links"] or []:
                    if ref["label"] not in PARTIAL or str(ref["source"]) not in sources:
                        continue
                    dest = ref["target"]
                    key = str(ref["target_unit"])
                    day = doc["effective_from"]
                    if ref["target_revision"] != latest.get(dest):
                        # Recheck only the section that was reviewed, not unrelated edits.
                        saved = db.execute(
                            "SELECT record FROM app.approvals WHERE revision=%s",
                            (ref["target_revision"],),
                        ).fetchone()
                        before = affected_unit(saved["record"], key, day) if saved else None
                        after = affected_unit(records[dest], key, day) if dest in records else None
                        if (
                            not before
                            or not after
                            or any(
                                before.get(k) != after.get(k)
                                for k in ("location", "text", "parent")
                            )
                        ):
                            raise HTTPException(
                                409,
                                f"Đối chiếu lại mục bị tác động trong liên kết của {doc['number']}.",
                            )
                    if ref.get("replaces_text") and ref["label"] != "Bãi bỏ một phần":
                        pair = (dest, key, day)
                        if pair in changes:
                            raise HTTPException(
                                409, "Kiểm tra điều khoản đích hoặc sửa đổi trùng ngày."
                            )
                        changes.add(pair)
                for link in doc["relations"]:
                    target = records.get(link["target"])
                    if not target:
                        raise HTTPException(409, "Văn bản được liên kết chưa được duyệt.")
                    if (
                        link["source_label"]
                        in ("Thay thế", "Bãi bỏ", "Hết hiệu lực", "Bãi bỏ một phần")
                        and target["effective_from"] >= doc["effective_from"]
                    ):
                        raise HTTPException(409, "Văn bản thay thế phải có hiệu lực sau bản cũ.")
                    if link["source_label"] == "Ban hành kèm theo":
                        if (
                            target["key"] in attachments
                            or target["key"] in attachments.values()
                            or doc["key"] in attachments
                        ):
                            raise HTTPException(
                                409,
                                "Kiểm tra lại liên kết ban hành kèm theo bị trùng hoặc lồng nhau.",
                            )
                        attachments[target["key"]] = doc["key"]
            # One release must not publish conflicting versions of the directory.
            pinned: dict[str, Any] = {}
            for doc in records.values():
                for org in doc.get("organizations", []):
                    if org.get("directory"):
                        identity = (org["name"], org["parent"], org["aliases"])
                        if pinned.setdefault(org["key"], identity) != identity:
                            raise HTTPException(
                                409, f"Đối chiếu lại đơn vị {org['key']} trong các bản đã duyệt."
                            )
            digest = files.store(
                root,
                json.dumps(list(records.values()), sort_keys=True, ensure_ascii=False).encode(),
            )
            if db.execute(
                """SELECT 1 FROM app.build_jobs j JOIN app.graph_targets t USING(job_id,target)
                WHERE snapshot_hash=%s AND state NOT IN ('Failed','Retired')
                AND j.embedding IS NOT DISTINCT FROM (SELECT embedding FROM app.build_settings)""",
                (digest,),
            ).fetchone():
                raise HTTPException(409, "Đã có bản này. Chưa có thay đổi mới.")
            snapshot = uuid4()
            db.execute("INSERT INTO app.data_snapshots VALUES(%s,%s)", (snapshot, digest))
            db.execute(
                """INSERT INTO app.snapshot_revisions SELECT %s,unnest(%s::uuid[])""",
                (snapshot, [row["id"] for row in rows]),
            )
        return releases.enqueue(
            db,
            request,
            actor,
            releases.BuildRequest(snapshot_id=snapshot, replace_backup=body.replace_backup),
        )
