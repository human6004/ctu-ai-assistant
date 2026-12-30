# Thiết kế Knowledge Graph Neo4j (CTU AI Assistant)

Tài liệu này cụ thể hóa schema **Temporal Legal Knowledge Graph** trên Neo4j theo mô hình **2 lớp**, bám sát dữ liệu mới nhất từ `CTU-pham-vi-dataset-nguon-thu-thap (1).html` (bản `20/12/2026`: **971 hồ sơ `in-scope`**, **140 đơn vị**, **1.167 cạnh quan hệ**, **194 `formReview`**) và khớp với định hướng khái niệm trong [KNOWLEDGE_GRAPH.md](../KNOWLEDGE_GRAPH.md) cùng [ADR-0005](../adr/0005-release-hai-instance-neo4j.md).

> Xem kèm sơ đồ trực quan chuẩn editorial: [thiet_ke_knowledge_graph_neo4j.html](thiet_ke_knowledge_graph_neo4j.html).

---

## 1. Kiến trúc 2 lớp (Không bị tắc vì chờ OCR)

- **Lớp 1 (Dựng được ngay từ JSON `20/12/2026`):** Chứa metadata văn bản, 3 trục kiểm duyệt (`disposition`, `validity_status`, `read_level`), cây 140 đơn vị (có `former_names`), 8 nhóm đối tượng, 178 quy trình, 234 biểu mẫu, 168 cạnh đổi hiệu lực/chuyển tiếp và các cạnh dẫn chiếu trực tiếp.
- **Lớp 2 (Nối thêm sau khi chạy OCR ở [phuong_an_ocr_local.md](phuong_an_ocr_local.md)):** Gắn cây điều khoản (`:LegalUnit`) và phiên bản nguyên văn có Vector/BM25 Index (`:LegalUnitVersion`) bên dưới `:LegalDocument`.

```mermaid
flowchart LR
    subgraph L1["Lớp 1 — Dựng ngay từ JSON 20/12/2026"]
        DOC["LegalDocument\n(519 legal · 28 ref · 12 bundle)\ndisposition · validity_status · read_level\ndomains[] · credibility_tier"]
        ORG["Organization (140 đơn vị)\nunit_type · former_names[]"]
        SUB["Subject (8 nhóm đối tượng)\nlecturer · civilservant · employee..."]
        EFF["LegalEffect / TransitionRule\n(168 cạnh sửa/thay/bãi/chuyển tiếp)\neffect_type · scope · effective_from · location"]
        PROC["Procedure (178 quy trình)"]
        FORM["Form (234 biểu mẫu · 194 formReview)\ncatalog_code · office_lead_code · sha256"]

        ORG -->|"BELONGS_TO (140 parent)"| ORG
        DOC -->|"ISSUED_BY / PUBLISHED_AT / APPLIES_TO_UNIT"| ORG
        DOC -->|"RECEIVED_BY (duties.receipt)"| ORG
        DOC -->|"APPLIES_TO_SUBJECT {conditions}"| SUB
        DOC -->|"CAUSES"| EFF
        EFF -->|"TARGETS"| DOC
        DOC -->|"BASED_ON / CITES / GUIDES / CONSOLIDATES"| DOC
        DOC -->|"ENACTS_PROCEDURE"| PROC
        DOC -->|"ISSUES_FORM / ATTACHED_TO"| FORM
        PROC -->|"USES_FORM"| FORM
        FORM -->|"VARIANT_OF (TC-TT <-> KHTC-TT)"| FORM
    end

    subgraph L2["Lớp 2 — Gắn thêm sau khi OCR"]
        LU["LegalUnit\n(Chương · Điều · Khoản · Phụ lục)\nID ổn định không đổi khi đánh số lại"]
        LUV["LegalUnitVersion\ntext nguyên văn · page_number · sha256\neffective_from/to · embedding[1024] + BM25"]

        DOC -->|"HAS_UNIT"| LU
        LU -->|"HAS_CHILD"| LU
        LU -->|"HAS_VERSION"| LUV
        EFF -.->|"TERMINATES / PRODUCES (khi tách tới Điều)"| LUV
    end
```

---

## 2. Đặc tả 8 Node cốt lõi & Ánh xạ từ JSON `20/12/2026`

| Node / Nhóm cạnh | Nguồn trong JSON `20/12/2026` | Thuộc tính chính | Vai trò cho `W1`, `W2`, `W3` |
|---|---|---|---|
| **`:LegalDocument`** | `records` (`legal` 519 · `reference` 28 · `bundle` 12) | `record_id` (PK), `number`, `label`, `level` (`ctu`/`law`), `disposition` (`keep`/`reference`), `validity_status` (`active`/`partial`/`replaced`/`expired`/`future`/`unknown`), `read_level` (`full`/`partial`/`screened`/`identity`/`link`), `credibility_tier` (`1..5`), `domains[]`, `topics[]`, **`issued_year` (`int`, 592/971 hồ sơ từ `1980..2027`)**, **`issued_date` (`date`, 575/971)**, **`effective_from` (`date`, ưu tiên `applicationStart` rồi `effective`, 351/971)**, **`effective_to` (`date`, từ `endedOn` hoặc ngày `REPLACE`/`REPEAL`, 102+)** | Trung tâm kiểm duyệt 3 trục, lọc thời gian `as_of` và định tuyến 7 domain; tách `PROMULGATES` khi 1 quyết định ban hành kèm quy chế. |
| **`:Organization`** | `140` mục `sources` có `unit=true` (`20` đơn vị có `formerNames`) | `unit_id` (PK), `name`, `unit_type`, `matched_names[]`, `former_names[]`, `url` | Nối `BELONGS_TO` theo `parent`; tách cứng 3 trục `ISSUED_BY` ≠ `PUBLISHED_AT` ≠ `APPLIES_TO_UNIT`; giải mã tên cũ (*Phòng Tài chính* → *Phòng Kế hoạch và Tài chính*). |
| **`:Subject`** | `audit.applicability` (`971/971` hồ sơ) + `AUDIENCE_LABELS` | `code` (PK: `shared`, `lecturer`, `specialist`, `manager`, `civilservant`, `employee`, `support`, `other`), `label` | Nối qua `APPLIES_TO_SUBJECT {employment, positions, conditions}` để `W1` lọc đúng đối tượng và `W1` trả đầu mối `RECEIVED_BY` / `IMPLEMENTED_BY` từ `duties` (`60` hồ sơ). |
| **`:LegalEffect`** & **`:TransitionRule`** | Nhóm cạnh đổi hiệu lực trong `edges`: `Sửa đổi, bổ sung` (56), `Thay thế` (68), `Thay thế một phần` (2), `Bãi bỏ` (14), `Bãi bỏ một phần` (8), `Chuyển tiếp` (20) + `60` `validity.transition` | `edge_id` (PK, vd. `QH-0001`), `effect_type`, `scope` (`DOCUMENT`/`UNIT`/`UNDETERMINED`), `effective_from`, `location`, `excerpt`, `evidence_url`, `verified` | Cho `W2` xác định hiệu lực tại `as_of` và trích nguyên văn điều khoản chuyển tiếp. |
| **Cạnh dẫn chiếu trực tiếp** | `Căn cứ` (455), `Dẫn chiếu` (268), `Dẫn chiếu điều khoản` (26), `Hướng dẫn thi hành` (17), `Hợp nhất` (9), `Phiên bản cũ hơn của` (11), `Khác phiên bản / phạm vi ký` (2) | `BASED_ON`, `CITES`, `GUIDES`, `CONSOLIDATES`, `OLDER_VERSION_OF`, `SIGNING_SCOPE_DIFF` (giữ `edge_id`, `location`, `evidence_url`, `verified`) | Cho `W2` và vòng `RETRIEVE_MORE` mở rộng dẫn chiếu chéo trong 1 bước Cypher (`< 15ms`). |
| **`:Procedure`** | `178` hồ sơ `category="procedure"` + `17` cạnh `Ban hành quy trình` | `record_id` (PK), `label`, `steps_verified`, `disposition`, `validity_status` | Trả trọn bộ bước quy trình và nối sang biểu mẫu bắt buộc/sử dụng. |
| **`:Form`** | `234` hồ sơ `category="form"` (`194 audit.formReview`) + `114` `Văn bản gốc biểu mẫu` + `44` `Biểu mẫu sử dụng` + `2` `Biến thể cùng mã` | `record_id` (PK), `catalog_code`, `office_lead_code`, `sha256`, `url`, `version_note` | Giữ riêng biến thể mã khi đơn vị đổi tên qua cạnh `VARIANT_OF` (vd. `03b/TC-TT` ↔ `03b/KHTC-TT`). |
| **`:LegalUnit`** & **`:LegalUnitVersion`** *(Lớp 2)* | Output Markdown/JSON sau OCR ([phuong_an_ocr_local.md](phuong_an_ocr_local.md)) | `LegalUnit`: `unit_uid` (PK ổn định), `kind` (`CHAPTER`/`ARTICLE`/`CLAUSE`/`APPENDIX`). `LegalUnitVersion`: `unit_version_id` (PK), `label_num`, `text`, `page_number`, `sha256`, `ocr_method`, `effective_from`, `effective_to`, `embedding[1024]` | Gắn Vector Index (`bge-m3`) + BM25 Full-text Index tiếng Việt ngay trên `:LegalUnitVersion`; nhảy 1 bước lên `:LegalDocument` lấy metadata kiểm duyệt. |

---

## 3. Ràng buộc & Index Neo4j (Cypher DDL)

```cypher
// Unique constraints (Lớp 1 + Lớp 2)
CREATE CONSTRAINT doc_id_unique IF NOT EXISTS
FOR (d:LegalDocument) REQUIRE d.record_id IS UNIQUE;

CREATE CONSTRAINT org_id_unique IF NOT EXISTS
FOR (o:Organization) REQUIRE o.unit_id IS UNIQUE;

CREATE CONSTRAINT subject_code_unique IF NOT EXISTS
FOR (s:Subject) REQUIRE s.code IS UNIQUE;

CREATE CONSTRAINT proc_id_unique IF NOT EXISTS
FOR (p:Procedure) REQUIRE p.record_id IS UNIQUE;

CREATE CONSTRAINT form_id_unique IF NOT EXISTS
FOR (f:Form) REQUIRE f.record_id IS UNIQUE;

CREATE CONSTRAINT effect_id_unique IF NOT EXISTS
FOR (e:LegalEffect) REQUIRE e.edge_id IS UNIQUE;

CREATE CONSTRAINT unit_uid_unique IF NOT EXISTS
FOR (u:LegalUnit) REQUIRE u.unit_uid IS UNIQUE;

CREATE CONSTRAINT unit_ver_unique IF NOT EXISTS
FOR (v:LegalUnitVersion) REQUIRE v.unit_version_id IS UNIQUE;

// Lookup & Temporal Range Indexes phục vụ W1/W2/as_of (< 2ms)
CREATE INDEX doc_validity_idx IF NOT EXISTS FOR (d:LegalDocument) ON (d.disposition, d.validity_status);
CREATE INDEX doc_issued_year_idx IF NOT EXISTS FOR (d:LegalDocument) ON (d.issued_year);
CREATE INDEX doc_effective_range_idx IF NOT EXISTS FOR (d:LegalDocument) ON (d.effective_from, d.effective_to);
CREATE INDEX luv_effective_range_idx IF NOT EXISTS FOR (v:LegalUnitVersion) ON (v.effective_from, v.effective_to);
CREATE INDEX org_name_idx IF NOT EXISTS FOR (o:Organization) ON (o.name);

// Vector Index (bge-m3, 1024 chiều, cosine) — Lớp 2 sau OCR
CREATE VECTOR INDEX luv_embedding_idx IF NOT EXISTS
FOR (v:LegalUnitVersion) ON (v.embedding)
OPTIONS {indexConfig: {`vector.dimensions`: 1024, `vector.similarity_function`: 'cosine'}};

// Full-text Index tiếng Việt (tách âm tiết, giữ dấu) — Lớp 2 sau OCR
CREATE FULLTEXT INDEX luv_fulltext_idx IF NOT EXISTS
FOR (v:LegalUnitVersion) ON EACH [v.text, v.label_num];
```

---

## 4. Bộ truy vấn Cypher mẫu cho Tier 3 (`W1`, `W2`, `W3`) & `RETRIEVE_MORE`

### 4.1. `W1` — Giải mã đơn vị theo tên cũ/mới & lấy đầu mối tiếp nhận (`RECEIVED_BY`)
```cypher
MATCH (o:Organization)
WHERE o.name = $unit_query
   OR $unit_query IN o.matched_names
   OR $unit_query IN o.former_names
OPTIONAL MATCH (d:LegalDocument {record_id: $record_id})-[:RECEIVED_BY]->(r:Organization)
RETURN o.unit_id AS resolved_unit_id, o.name AS current_name,
       o.former_names AS former_names, r.name AS receipt_unit;
```

### 4.2. `W2` — Kiểm tra hiệu lực tại `as_of` & kéo trọn bộ Biểu mẫu (kèm biến thể `VARIANT_OF`)
```cypher
MATCH (d:LegalDocument {record_id: $record_id})
OPTIONAL MATCH (eff:LegalEffect)-[:TARGETS]->(d)
WHERE eff.effective_from <= $as_of
OPTIONAL MATCH (src:LegalDocument)-[:CAUSES]->(eff)
OPTIONAL MATCH (d)-[:ENACTS_PROCEDURE]->(p:Procedure)-[:USES_FORM]->(f:Form)
OPTIONAL MATCH (f)-[:VARIANT_OF]-(fv:Form)
RETURN d.record_id AS doc_id, d.issued_year AS issued_year,
       d.effective_from AS effective_from, d.effective_to AS effective_to,
       d.disposition AS disposition,
       d.validity_status AS validity_status, d.read_level AS read_level,
       collect(DISTINCT {type: eff.effect_type, from: eff.effective_from, by: src.number, loc: eff.location}) AS effects,
       collect(DISTINCT {code: f.catalog_code, office_code: f.office_lead_code, url: f.url, variant: fv.office_lead_code}) AS forms;
```

### 4.3. `W3` — Hybrid 1-hop Enrichment từ Top-6..7 `LegalUnitVersion` (lọc theo `as_of`)
```cypher
UNWIND $unit_version_ids AS vid
MATCH (d:LegalDocument)-[:HAS_UNIT]->(:LegalUnit)-[:HAS_CHILD*0..4]->(u:LegalUnit)-[:HAS_VERSION]->(v:LegalUnitVersion {unit_version_id: vid})
WHERE d.disposition IN ['keep', 'reference']
  AND (v.effective_from IS NULL OR v.effective_from <= $as_of)
  AND (v.effective_to IS NULL OR $as_of < v.effective_to)
OPTIONAL MATCH (d)-[:APPLIES_TO_UNIT]->(o:Organization)
OPTIONAL MATCH (d)-[:RECEIVED_BY]->(rc:Organization)
RETURN v.unit_version_id AS vid, v.text AS text, v.page_number AS page, v.sha256 AS sha256,
       v.effective_from AS ver_effective_from, v.effective_to AS ver_effective_to,
       d.record_id AS doc_id, d.number AS doc_number, d.issued_year AS issued_year,
       d.effective_from AS doc_effective_from, d.effective_to AS doc_effective_to,
       d.disposition AS disposition,
       d.validity_status AS validity_status, d.read_level AS read_level,
       d.credibility_tier AS credibility_tier,
       collect(DISTINCT o.unit_id) AS applied_units,
       collect(DISTINCT rc.name) AS receipt_units
ORDER BY d.issued_year DESC;
```

### 4.4. `RETRIEVE_MORE` — Mở rộng dẫn chiếu chéo 1 bước
```cypher
MATCH (d:LegalDocument {record_id: $record_id})-[rel:BASED_ON|CITES|GUIDES|CONSOLIDATES]->(target:LegalDocument)
WHERE target.disposition = 'keep'
RETURN target.record_id AS doc_id, target.number AS doc_number,
       target.label AS label, type(rel) AS rel_type, rel.location AS location,
       target.validity_status AS validity_status, target.issued_year AS issued_year
LIMIT 5;
```

### 4.5. Quy tắc 4 tầng phân biệt Văn bản Cũ vs. Mới

Vì có **~379/971 hồ sơ không ghi năm trực tiếp** (chủ yếu biểu mẫu rời, quy trình, trang hướng dẫn) và hai văn bản khác năm vẫn có thể *bổ sung* cho nhau thay vì thay thế nhau, hệ thống **không** chỉ so mỗi `issued_year`. Thứ tự ưu tiên từ chắc nhất xuống mềm nhất:

1. **Tầng 1 — Cạnh đồ thị tường minh (100% chắc chắn):** Dùng **159 cạnh** có sẵn (`Thay thế` 68, `Sửa đổi, bổ sung` 56, `Bãi bỏ` 14, `Phiên bản cũ hơn của` 11, `Bãi bỏ một phần` 8, `Thay thế một phần` 2). Ví dụ `QĐ 956 (2024)` nối qua `:LegalEffect {type: REPLACE, effective_from: 2024-03-25}` tới `QĐ 2536 (2017)` → bản 2017 chắc chắn là bản cũ từ `25/03/2024`.
2. **Tầng 2 — 4 thuộc tính thời gian chuẩn hóa + kế thừa cho biểu mẫu/quy trình:**
   - `:LegalDocument` và `:LegalUnitVersion` đều giữ `issued_year` (`int`, Range Index), `issued_date` (`date`), `effective_from` (`date`), `effective_to` (`date`).
   - Với **~379 biểu mẫu/quy trình không ghi năm**, khi ETL sẽ kế thừa `issued_year` / `effective_from` từ **văn bản gốc ban hành nó** qua `ISSUES_FORM` / `ENACTS_PROCEDURE` (đánh dấu cờ `date_inherited = true`).
3. **Tầng 3 — Lọc theo ngày xét `as_of` + `:TransitionRule`:** Chọn phiên bản thỏa `effective_from <= as_of AND (effective_to IS NULL OR as_of < effective_to)`, đồng thời kiểm tra **60 `:TransitionRule`** (`Chuyển tiếp`) cho trường hợp sự việc cũ vẫn áp dụng bản cũ.
4. **Tầng 4 — Chốt chặn chống đoán bừa:** Nếu **không có** cạnh `REPLACE`/`REPEAL` và `validity_status = "unknown"` (**694/971 hồ sơ**), tuyệt đối **không tự mặc định năm lớn hơn là đã thay thế bản cũ** — trả cả hai kèm `issued_year` và cảnh báo đối chiếu hiệu lực.

---

## 5. Ranh giới giữa Neo4j và PostgreSQL

- **Neo4j (`blue`/`green` — [ADR-0005](../adr/0005-release-hai-instance-neo4j.md)):** Chỉ chứa **Graph Release chỉ đọc, bất biến** (dữ liệu pháp lý, tổ chức, quan hệ, biểu mẫu, điều khoản, embedding). Đổi phiên bản qua cơ chế kích hoạt/rollback toàn bộ instance.
- **PostgreSQL:** Giữ toàn bộ dữ liệu động và dữ liệu cá nhân (`users`, `sessions`, `conversations`, `messages`, `memory`, `audit_log`, `build_jobs`, `release registry`). Tuyệt đối **không** ghi dữ liệu cá nhân hoặc lịch sử chat vào Neo4j.
