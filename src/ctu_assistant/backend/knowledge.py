"""Versioned editorial content. Only the server constructs approved Builder input."""

import json
import re
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from hashlib import sha256
from pathlib import Path
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Body, Depends, HTTPException, Request
from psycopg.rows import DictRow
from psycopg.types.json import Jsonb
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    field_validator,
)

from ctu_assistant import audit, files, pdf, registry

from . import identity, releases
from .identity import DB, Bearer, Pool, UserProfile
from .limits import check_ip

router = APIRouter(prefix="/knowledge", dependencies=[Depends(check_ip)])
DOC = "/documents/{document_id}"
type Text = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=500, pattern=r"^[^\x00\f]*$")
]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Section(Input):
    location: Text
    page: int = Field(ge=1, le=100, strict=True)
    text: str = Field(min_length=1, max_length=100000, pattern=r"^[^\x00\f]+$")


class Link(Input):
    source: int = Field(ge=0)
    label: Literal["Căn cứ", "Dẫn chiếu", "Sửa đổi", "Thay thế", "Ban hành kèm theo"]
    target: UUID


class Content(Input):
    number: Text = ""
    title: Text = ""
    issuer: Text = ""
    issued: date | None = None
    effective_from: date | None = None
    effective_to: date | None = None
    units: list[Section] = Field(min_length=1, max_length=3000)
    relations: list[Link] = Field(default_factory=list, max_length=500)

    @field_validator("issued", "effective_from", "effective_to", mode="before")
    @classmethod
    def calendar_date(cls, value: object) -> object:
        if value is not None and (
            not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value)
        ):
            raise ValueError
        return value


class Edit(Input):
    revision: UUID
    content: Content


class Approval(Input):
    revision: UUID
    public: Literal[True]


class Prepare(Input):
    replace_backup: UUID | None = None
    restore: UUID | None = None


@contextmanager
def access(request: Request, credentials: Bearer) -> Iterator[tuple[DB, UserProfile, Path]]:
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


def document(db: DB, key: UUID, revision: UUID | None = None) -> DictRow:
    row = db.execute(
        """
        SELECT d.id, r.id AS revision,r.sequence,r.content,a.revision IS NOT NULL AS approved,
               d.boxes FROM app.documents d JOIN app.revisions r ON d.id=r.document_id
        LEFT JOIN app.approvals a ON a.revision=r.id
        WHERE d.id=%s AND (%s::uuid IS NULL OR r.id=%s)
        ORDER BY r.sequence DESC LIMIT 1""",
        (key, revision, revision),
    ).fetchone()
    if not row:
        raise HTTPException(404, "Không tìm thấy phiên bản.")
    row["history"] = db.execute(
        """
        SELECT r.id AS revision,r.sequence,r.created_at,a.reviewed_at
        FROM app.revisions r LEFT JOIN app.approvals a ON r.id=a.revision
        WHERE r.document_id=%s ORDER BY sequence DESC""",
        (key,),
    ).fetchall()
    return row


def save(
    db: DB, request: Request, actor: UserProfile, key: UUID, number: int, content: Content
) -> DictRow:
    db.execute(
        """INSERT INTO app.revisions(document_id,sequence,author,content)
        VALUES (%s,%s,%s,%s)""",
        (key, number, actor.id, Jsonb(content.model_dump(mode="json"))),
    )
    result = document(db, key)
    audit.record(
        db,
        request.state.request_id,
        actor.id,
        "upload_document" if number == 1 else "edit_document",
        "success",
        target=result["revision"],
    )
    return result


def extracted_content(units: list[dict[str, Any]]) -> Content:
    header = units[0]["text"][:2000]
    number = re.search(r"\bSố\s*:\s*([\w./-]{1,100})", header, re.IGNORECASE)
    issued = re.search(
        r"\bngày\s+(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+(\d{4})\b", header, re.IGNORECASE
    )
    title = re.search(r"^Về (?:việc )?.{1,490}$", header, re.MULTILINE)
    content = Content(
        units=[Section.model_validate(u) for u in units],
        number=number[1] if number else "",
        title=title[0] if title else "",
    )
    if issued:
        try:
            content.issued = date(int(issued[3]), int(issued[2]), int(issued[1]))
        except ValueError:
            pass
    return content


@router.post("/upload", operation_id="uploadDocument")
def upload(
    request: Request,
    credentials: Bearer,
    data: Annotated[bytes, Body(media_type="application/pdf")],
) -> dict[str, Any]:
    with access(request, credentials) as (db, actor, root):
        digest = sha256(data).hexdigest()
        if db.execute("SELECT 1 FROM app.documents WHERE pdf_hash=%s", (digest,)).fetchone():
            raise HTTPException(409, "Tệp đã có trong kho. Mở tài liệu để sửa.")
        units = pdf.parse(data)
        boxes = [unit.pop("bounds") for unit in units]
        try:
            content = extracted_content(units)
        except ValidationError as exc:
            raise HTTPException(422, "Bản trích quá dài hoặc chứa ký tự không hỗ trợ.") from exc
        key = uuid4()
        inserted = db.execute(
            "INSERT INTO app.documents VALUES (%s,%s,%s) ON CONFLICT (pdf_hash) DO NOTHING",
            (key, files.store(root, data), Jsonb(boxes)),
        )
        if not inserted.rowcount:
            raise HTTPException(409, "Tệp đã có trong kho. Mở tài liệu để sửa.")
        return save(db, request, actor, key, 1, content)


@router.get(DOC, operation_id="getDocument")
def get_document(
    request: Request, credentials: Bearer, document_id: UUID, revision: UUID | None = None
) -> dict[str, Any]:
    with access(request, credentials) as (db, _, _root):
        return document(db, document_id, revision)


@router.get(DOC + "/pages/{page}", operation_id="documentPage")
def page_image(request: Request, credentials: Bearer, document_id: UUID, page: int) -> str:
    with access(request, credentials) as (db, _, root):
        row = db.execute(
            "SELECT pdf_hash FROM app.documents WHERE id=%s", (document_id,)
        ).fetchone()
        if not row or page < 1:
            raise HTTPException(404, "Không tìm thấy trang.")
        return str(pdf.parse(files.read(root, row["pdf_hash"]), page))


@router.post(DOC, operation_id="editDocument")
def edit(request: Request, credentials: Bearer, document_id: UUID, body: Edit) -> dict[str, Any]:
    with access(request, credentials) as (db, actor, _):
        db.execute("SELECT pg_advisory_xact_lock(709)")
        old = document(db, document_id)
        if old["revision"] != body.revision:
            raise HTTPException(409, "Đã có bản sửa mới hơn. Hãy tải lại.")
        content = body.content
        if [u.page for u in content.units] != [u["page"] for u in old["content"]["units"]]:
            raise HTTPException(422, "Không thể thay vị trí nguồn.")
        if any(not u.location or not u.text.strip() for u in content.units) or any(
            link.source >= len(content.units) or link.target == document_id
            for link in content.relations
        ):
            raise HTTPException(422, "Kiểm tra tên mục, nội dung và văn bản liên quan.")
        if old["content"] == content.model_dump(mode="json"):
            return old
        return save(db, request, actor, document_id, old["sequence"] + 1, content)


def record(root: Path, key: UUID, content: Content) -> dict[str, Any]:
    start = content.effective_from
    if not (content.number and content.title and content.issuer and content.issued and start):
        raise HTTPException(422, "Điền đủ thông tin và ngày hiệu lực trước khi duyệt.")
    if content.effective_to and content.effective_to <= start:
        raise HTTPException(422, "Ngày hết hiệu lực phải sau ngày bắt đầu.")
    pages = [bytearray() for _ in range(content.units[-1].page)]
    units = []
    parents: dict[int, str] = {}
    for i, section in enumerate(content.units):
        page = pages[section.page - 1]
        item = section.model_dump()
        item.update(key=str(i), offset=len(page))
        page.extend(section.text.encode() + b"\n")
        for level, name in enumerate(pdf.LABELS):
            if match := re.fullmatch(name + r"\s+(\S+)", section.location, re.IGNORECASE):
                parents = {n: k for n, k in parents.items() if n < level}
                item.update(
                    kind=pdf.KINDS[level],
                    number=match[1],
                    parent=parents.get(max(parents, default=-1)),
                )
                parents[level] = str(i)
                break
        units.append(item)
    links = []
    for link in content.relations:
        if link.label == "Sửa đổi":
            raise HTTPException(
                422,
                "Cần đối chiếu phần sửa đổi với điều khoản cũ. Hiện chỉ lưu được bản nháp.",
            )
        links.append(
            {
                "source": str(link.source),
                "source_label": link.label,
                "target": str(link.target),
                "verified": True,
                "effective_from": start.isoformat() if link.label == "Thay thế" else None,
            }
        )
    return dict(
        **content.model_dump(mode="json", exclude={"units", "relations"}),
        key=str(key),
        kind="Document",
        method="manual",
        distribution="all",
        approved=True,
        publish_metadata=True,
        units=units,
        relations=links,
        source_hash=files.store(root, b"\f".join(pages)),
    )


@router.post(DOC + "/approve", operation_id="approveDocument")
def approve(
    request: Request, credentials: Bearer, document_id: UUID, body: Approval
) -> dict[str, Any]:
    with access(request, credentials) as (db, actor, root):
        db.execute("SELECT pg_advisory_xact_lock(709)")
        row = document(db, document_id)
        if body.revision != row["revision"] or row["approved"]:
            raise HTTPException(409, "Bản này đã duyệt hoặc đã có thay đổi. Hãy tải lại.")
        data = record(root, document_id, Content.model_validate(row["content"]))
        if db.execute(
            """SELECT 1 FROM app.approvals a JOIN app.revisions r ON a.revision=r.id
            WHERE r.document_id<>%s AND lower(a.record->>'number')=lower(%s)
            AND lower(a.record->>'issuer')=lower(%s) AND left(a.record->>'issued',4)=left(%s,4)""",
            (document_id, data["number"], data["issuer"], data["issued"]),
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


@router.get("", operation_id="knowledgeLibrary")
def library(request: Request, credentials: Bearer) -> dict[str, Any]:
    with access(request, credentials) as (db, _, _root):
        docs = db.execute("""
            SELECT DISTINCT ON (r.document_id) r.document_id AS id,r.id AS revision,
            r.content->>'title' AS title,r.content->>'number' AS number,r.content->>'issuer' AS issuer,
            r.sequence,r.created_at,a.reviewed_at,active.revision AS published
            FROM app.revisions r LEFT JOIN app.approvals a ON r.id=a.revision
            LEFT JOIN (SELECT pr.document_id,s.revision FROM app.snapshot_revisions s
              JOIN app.revisions pr ON pr.id=s.revision JOIN app.build_jobs j USING(snapshot_id)
              WHERE j.state='Active') active ON active.document_id=r.document_id
            ORDER BY r.document_id,r.sequence DESC""").fetchall()
        jobs = db.execute("""
            SELECT j.release_id,j.created_at,j.state,t.job_id IS NOT NULL AS available,
            j.staging->'diff'->>'base_release_id' AS base,
            j.report->'errors' AS errors,
            (SELECT jsonb_object_agg(r.document_id,jsonb_build_object(
              'id',r.id,'title',r.content->>'title','number',r.content->>'number','sequence',r.sequence)) FROM app.snapshot_revisions s
             JOIN app.revisions r ON r.id=s.revision WHERE s.snapshot_id=j.snapshot_id) AS revisions
            FROM app.build_jobs j LEFT JOIN app.graph_targets t USING(job_id,target)
            ORDER BY j.created_at DESC""").fetchall()
        return {"documents": docs, "jobs": jobs}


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
            rows = db.execute("""
                SELECT DISTINCT ON (r.document_id) r.document_id,r.id,a.record
                FROM app.revisions r JOIN app.approvals a ON a.revision=r.id
                ORDER BY r.document_id,r.sequence DESC""").fetchall()
            if not rows:
                raise HTTPException(409, "Chưa có nội dung đã duyệt.")
            records = {str(row["document_id"]): row["record"] for row in rows}
            active = db.execute(
                "SELECT snapshot_hash FROM app.build_jobs WHERE state='Active'"
            ).fetchone()
            if active:
                for saved in json.loads(files.read(root, active["snapshot_hash"])):
                    records.setdefault(saved["key"], saved)
            attachments: dict[str, str] = {}
            for row in rows:
                doc = row["record"]
                for link in doc["relations"]:
                    target = records.get(link["target"])
                    if not target:
                        raise HTTPException(409, "Văn bản được liên kết chưa được duyệt.")
                    if (
                        link["source_label"] == "Thay thế"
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
            digest = files.store(
                root,
                json.dumps(list(records.values()), sort_keys=True, ensure_ascii=False).encode(),
            )
            if db.execute(
                """SELECT 1 FROM app.build_jobs j JOIN app.graph_targets t USING(job_id,target)
                WHERE snapshot_hash=%s AND state NOT IN ('Failed','Retired')""",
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
