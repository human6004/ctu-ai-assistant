"""Editorial records and organization history stay outside the approved corpus."""

from datetime import date
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

from fastapi import HTTPException
from psycopg.types.json import Jsonb
from pydantic import Field, HttpUrl, StringConstraints

from ctu_assistant.ingestion import Content, Input, Text

from .identity import DB

type Name = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=500, pattern=r"^[^\x00\f]+$"),
]
type Code = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9._-]{1,80}$")]


class Organization(Input):
    code: Code
    name: Name
    version: int = 0
    aliases: list[Name] = Field(default_factory=list)
    parent: Code | None = None
    active: bool = True
    successor: Code | None = None
    reviewed: bool = False
    group: Text = ""


class Move(Input):
    owner: Code | None
    versions: dict[UUID, int] = Field(min_length=1, max_length=300)


class Reference(Input):
    label: Name
    target: UUID | None = None
    number: Text = ""
    location: Text = ""
    evidence: Text = ""
    url: HttpUrl | None = None
    external: Text = ""
    checked: bool = False


class Dossier(Input):
    id: UUID = Field(default_factory=uuid4)
    version: int = 0
    external: Code | None = None
    title: Name
    number: Text = ""
    issued: Text = ""
    kind: Literal["legal", "form", "procedure", "reference", "bundle", "consolidated"] = "legal"
    issuer: Text = ""
    issued_by: Code | None = None
    owner: Code | None = None
    applies: list[Code] = Field(default_factory=list)
    audience: Text = ""
    university_wide: bool = False
    urls: list[HttpUrl] = Field(default_factory=list)
    sources: list[Text] = Field(default_factory=list)
    hashes: list[Annotated[str, Field(pattern="^[0-9a-f]{64}$")]] = Field(default_factory=list)
    review: date | None = None
    note: str = Field(default="", max_length=5000, pattern=r"^[^\x00]*$")
    withdrawn: bool = False
    links: list[Reference] = Field(default_factory=list, max_length=500)


def directory(db: DB) -> dict[str, Organization]:
    return {
        r["code"]: Organization(**r["data"], version=r["version"])
        for r in db.execute("SELECT * FROM app.directory")
    }


def organize(db: DB, author: UUID, unit: Organization) -> None:
    db.execute("SELECT pg_advisory_xact_lock(709)")
    orgs = directory(db)
    old = orgs.get(unit.code)
    if unit.version != (old.version if old else 0):
        raise HTTPException(409, "Đã có thay đổi đơn vị. Tải lại để đối chiếu.")
    if old and old.name != unit.name and old.name not in unit.aliases:
        unit.aliases.append(old.name)
    if unit.active and unit.successor:
        raise HTTPException(422, "Chỉ chọn đơn vị kế thừa khi đã ngừng hoạt động.")
    if unit.active and unit.parent and (unit.parent not in orgs or not orgs[unit.parent].active):
        raise HTTPException(422, "Cần chọn đơn vị cha đang hoạt động.")
    if not unit.active and any(o.active and o.parent == unit.code for o in orgs.values()):
        raise HTTPException(409, "Chuyển hoặc ngừng các đơn vị con trước.")
    orgs[unit.code] = unit
    for field in ("parent", "successor"):
        code = getattr(unit, field)
        while code:
            if code == unit.code or code not in orgs:
                raise HTTPException(422, "Đơn vị không tồn tại hoặc quan hệ tạo vòng lặp.")
            code = getattr(orgs[code], field)
    db.execute(
        "INSERT INTO app.organizations(code,version,data,author) VALUES(%s,%s,%s,%s)",
        (unit.code, unit.version + 1, Jsonb(unit.model_dump(exclude={"version"})), author),
    )


def save(db: DB, author: UUID, doc: Dossier) -> None:
    db.execute("SELECT pg_advisory_xact_lock(709)")
    prior = db.execute(
        "SELECT version,external,data->>'owner' AS owner FROM app.catalog WHERE id=%s", (doc.id,)
    ).fetchone()
    if (
        doc.version != (prior["version"] if prior else 0)
        or (prior and prior["external"] != doc.external)
        or (
            doc.external
            and db.execute(
                "SELECT 1 FROM app.catalog WHERE external=%s AND id<>%s", (doc.external, doc.id)
            ).fetchone()
        )
    ):
        raise HTTPException(409, "Mã nguồn trùng hoặc hồ sơ đã thay đổi. Tải lại để đối chiếu.")
    orgs = directory(db)
    if any(x and x not in orgs for x in [doc.owner, doc.issued_by, *doc.applies]):
        raise HTTPException(422, "Đơn vị chưa có trong danh bạ.")
    if doc.owner and not orgs[doc.owner].active and (not prior or prior["owner"] != doc.owner):
        raise HTTPException(422, "Đơn vị quản lý đã ngừng hoạt động.")
    if doc.university_wide and doc.applies:
        raise HTTPException(422, "Chọn toàn đại học hoặc các đơn vị cụ thể.")
    targets = {link.target for link in doc.links if link.target}
    if targets:
        found = db.execute(
            """SELECT id FROM app.catalog WHERE id=ANY(%s)
                UNION SELECT document_id FROM app.revisions WHERE document_id=ANY(%s)""",
            (list(targets), list(targets)),
        ).fetchall()
        if doc.id in targets or len(found) != len(targets):
            raise HTTPException(422, "Kiểm tra lại hồ sơ đích.")
    for link in doc.links:
        if (not link.target and (link.checked or not link.number)) or (
            link.checked and not (link.evidence or link.url)
        ):
            raise HTTPException(422, "Kiểm tra văn bản đích, số hiệu và bằng chứng.")
    db.execute(
        "INSERT INTO app.dossiers(id,version,external,data,author) VALUES(%s,%s,%s,%s,%s)",
        (
            doc.id,
            doc.version + 1,
            doc.external,
            Jsonb(doc.model_dump(mode="json", exclude={"version", "id", "external"})),
            author,
        ),
    )


def move(db: DB, author: UUID, batch: Move) -> list[UUID]:
    db.execute("SELECT pg_advisory_xact_lock(709)")
    if (
        batch.owner
        and not db.execute(
            """SELECT 1 FROM app.directory WHERE code=%s AND data @> '{"active":true}'""",
            (batch.owner,),
        ).fetchone()
    ):
        raise HTTPException(422, "Chọn đơn vị quản lý đang hoạt động.")
    moved = db.execute(
        """INSERT INTO app.dossiers(id,version,external,data,author)
        SELECT id,version+1,external,data || jsonb_build_object('owner',%s::text),%s
        FROM app.catalog WHERE version=(%s::jsonb ->> id::text)::int RETURNING id""",
        (batch.owner, author, Jsonb({str(k): v for k, v in batch.versions.items()})),
    )
    failed = set(batch.versions) - {row["id"] for row in moved}
    # Uploads without a dossier start at version zero.
    for row in db.execute(
        """SELECT DISTINCT ON (document_id) document_id,content,i.name FROM app.revisions r
        LEFT JOIN app.imports i ON i.id=coalesce(r.source_id,r.document_id)
        WHERE document_id=ANY(%s) AND NOT EXISTS (SELECT 1 FROM app.catalog WHERE id=r.document_id)
        ORDER BY document_id,sequence DESC""",
        ([k for k, v in batch.versions.items() if v == 0],),
    ):
        key = row["document_id"]
        c = Content.model_validate(row["content"])
        doc = Dossier(
            id=key,
            owner=batch.owner,
            title=c.title or row["name"] or "Chưa đặt tên",
            number=c.number,
            issuer=c.issuer,
            issued=str(c.issued or ""),
            kind=c.classification,
            issued_by=c.issued_by or None,
            applies=c.applies,
            university_wide=c.university_wide,
        )
        save(db, author, doc)
        failed.remove(key)
    return list(failed)


def inventory(db: DB) -> list[dict[str, Any]]:
    return db.execute("""SELECT id,external,version,data->>'title' title,data->>'number' number,
        data->>'kind' kind,data->>'issued' issued,data->>'issuer' issuer,data->>'issued_by' issued_by,
        data->>'owner' AS owner,data->'university_wide' university_wide,data->'applies' applies,data->>'review' review,data->'withdrawn' withdrawn,
        data->'links' @> '[{"checked":false}]'::jsonb AS pending
        FROM app.catalog ORDER BY saved DESC""").fetchall()


def detail(db: DB, key: UUID) -> dict[str, Any]:
    rows = db.execute(
        """SELECT version,external,data,saved FROM app.dossiers WHERE id=%s ORDER BY version DESC""",
        (key,),
    ).fetchall()
    # Prefer the clause evidence when a dossier link has also been recorded in the editor.
    links = db.execute(
        """
        WITH latest AS (
            SELECT DISTINCT ON(document_id) document_id,content,a.revision IS NOT NULL AS approved
            FROM app.revisions r LEFT JOIN app.approvals a ON a.revision=r.id
            ORDER BY document_id,sequence DESC
        ), edited AS (
            SELECT document_id AS id, link || jsonb_build_object(
                'location',content->'units'->((link->>'source')::int)->>'location',
                'evidence',left(content->'units'->((link->>'source')::int)->>'text',500),
                'checked',approved) AS link
            FROM latest CROSS JOIN LATERAL jsonb_array_elements(content->'relations') link
        ), refs AS (
            SELECT * FROM edited
            UNION ALL
            SELECT c.id,l FROM app.catalog c CROSS JOIN LATERAL jsonb_array_elements(data->'links') l
            WHERE l->>'target' IS NOT NULL AND NOT EXISTS (
                SELECT 1 FROM edited e WHERE e.id=c.id AND e.link->>'target'=l->>'target'
                AND e.link->>'label'=l->>'label' AND e.link->>'location'=l->>'location')
        ), targets AS (
            SELECT link->>'target' FROM refs WHERE id=%(key)s AND link->>'label' IN
                ('Sửa đổi','Bổ sung','Sửa đổi, bổ sung','Thay thế','Bãi bỏ','Hết hiệu lực',
                 'Bãi bỏ một phần','Thay thế một phần')
        )
        SELECT id,link FROM refs WHERE link->>'target'=%(text)s OR
            (link->>'target' IN (SELECT * FROM targets) AND id<>%(key)s
             AND id::text NOT IN (SELECT * FROM targets))
        """,
        {"key": key, "text": str(key)},
    ).fetchall()
    incoming = [r for r in links if r["link"]["target"] == str(key)]
    impact = [r for r in links if r["link"]["target"] != str(key)]
    return {"history": rows, "incoming": incoming, "impact": impact}


def apply_scope(db: DB, content: Content, record: dict[str, Any]) -> None:
    record["classification"] = content.classification
    if not (content.university_wide or content.issued_by or content.applies or content.subjects):
        return
    source = str(content.scope_source)
    if source not in {u["key"] for u in record["units"]}:
        raise HTTPException(422, "Chọn mục đã đối chiếu làm căn cứ phạm vi.")
    units = directory(db)
    selected: dict[str, Any] = {}
    for key in [*content.applies, content.issued_by]:
        while key and key not in selected:
            item = units.get(key)
            if not item or not item.reviewed:
                raise HTTPException(422, "ADMIN cần kiểm tra đơn vị và cấp trên trước khi duyệt.")
            selected[key] = {
                "key": key,
                "name": item.name,
                "parent": item.parent,
                "aliases": item.aliases,
                "directory": True,
                "verified": True,
                "source": source,
            }
            key = item.parent or ""
    record["organizations"] = list(selected.values())
    if content.issued_by:
        record["issuer_code"] = content.issued_by
    if content.applies or content.subjects:
        for unit in record["units"]:
            unit["application"] = {
                "verified": True,
                "organizations": content.applies,
                "subjects": {"occupation": content.subjects} if content.subjects else {},
            }
