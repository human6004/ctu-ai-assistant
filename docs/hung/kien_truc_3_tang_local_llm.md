# Kiến trúc Multi-Agent 3 Tầng tối ưu cho Local LLM (CTU AI Assistant)

Tài liệu này mô tả bản thiết kế kế thừa khung **CTU-Chat Three-Tier Architecture** nhưng được tối ưu lại luồng thực thi cho **1 GPU Local LLM (`vLLM`) kết hợp Laptop Docker Compose**, bám sát các ràng buộc hiện có của dự án:

- **Chế độ mô hình:** `Local model` chạy chính qua `vLLM` (1 GPU Colab Pro mở tunnel HTTPS hoặc máy chủ trường), bật `--enable-prefix-caching` (và `--enable-lora` nếu dùng Multi-LoRA). Xem [ADR-0001](../adr/0001-hai-che-do-mo-hinh.md) và [DEPLOYMENT.md §1.1](../DEPLOYMENT.md#11-giai-đoạn-luận-văn-confirmed-11122026).
- **Cơ chế hiển thị (`H1`):** Phát sự kiện tiến trình qua SSE trong lúc xử lý; chỉ hiển thị nội dung câu trả lời sau khi đã qua kiểm chứng. Xem [AI_PIPELINE.md §7.3](../AI_PIPELINE.md#73-phương-án-hiển-thị).
- **Phạm vi dữ liệu (cập nhật `20/12/2026` theo `CTU-pham-vi-dataset-nguon-thu-thap (1).html`):** Tổng **1.019 hồ sơ**, trong đó **971 hồ sơ trong phạm vi (`scope = "in"`)** gồm 652 CTU + 319 pháp luật bên ngoài (`0 candidate` chưa phân loại, `0 outside`; chia theo loại: 519 `legal`, 234 `form`, 178 `procedure`, 28 `reference`, 12 `bundle`), **1.167 cạnh quan hệ** (8 nhóm `classifyTopicEdgeGroup`), **140 đơn vị** (8 nhóm `ORG_GROUPS`). Trung bình **2,15 chủ đề/hồ sơ** và **418/971 hồ sơ (43,0%)** vắt ngang từ 2 domain trở lên.
- **Lưu ý ranh giới phân quyền:** `PolicyEngine` / `CourseCatalog` trong sơ đồ phản ánh phương án đề xuất ở [SRS phân quyền RAG liên đơn vị](SRS_module_phan_quyen_rag_lien_don_vi.md). Trên nhánh `master` hiện tại, [ADR-0002](../adr/0002-khong-phan-quyen-van-ban.md) (`CONFIRMED`) quy định chưa phân quyền theo từng văn bản mà chỉ lọc/ưu tiên phạm vi áp dụng (`FR-QA-16`). Nếu muốn chặn cứng `unit_internal`, cần có ADR mới thay thế ADR-0002.

---

## 1. Sơ đồ tổng thể Kiến trúc 3 Tầng

Điểm khác biệt cốt lõi so với bản ReAct 3-Tier cũ (kéo API LLM): **đảo bước thực thi Tier 3 (Tools & Stores) lên chạy song song trên Laptop ngay sau `Supervisor`**, trước khi gọi Tier 2 (`Domain Generator`), nhằm triệt tiêu vòng lặp tool-calling khứ hồi qua tunnel. Bản cập nhật `20/12/2026` bổ sung **bộ phân loại kiểm duyệt 3 trục** (`disposition`, `readLevel`, `validity.status`), **3 vai trò đơn vị** (`Issued`/`Published`/`Applied`) và `formReview` từ dataset mới.

```mermaid
flowchart TB
    subgraph T1["Tier 1 — API, Session & LLM Supervisor Routing"]
        Q["Staff Query + UserContext (unit_ids, role) | Laptop CPU"]
        MEM["PostgreSQL Session & Memory | Laptop Docker"]
        SUP["Supervisor Node | GPU vLLM /no_think, Guided JSON <= 100 tok\n(tùy chọn lora-router) · standalone_q · route · domains[1..2] · slots · sub_queries"]
        META["Trả ngay qua SSE (greeting / out_of_scope / CLARIFY sớm)\n~0.4–0.6s · 0 truy xuất · 0 Generator"]

        Q --> MEM
        MEM --> SUP
        SUP -->|"route: greeting / out_of_scope / clarify sớm"| META
    end

    subgraph T3["Tier 3 (Chạy TRƯỚC Tier 2) — Parallel Deterministic Workers | Laptop Docker, 0 GPU, ~50–150ms"]
        PRE["Prefetch Orchestrator (asyncio.gather)"]
        W1["1. Unit, Applicability & Policy Worker\n3 vai trò đơn vị (Issued/formerNames · Published · Applied)\naudit.applicability (employment, positions, duties.receipt)\nCourseCatalog · PolicyEngine (nếu bật) · soft-boost domains"]
        W2["2. Knowledge Graph & Validity Worker (Neo4j)\n8 nhóm cạnh (1.167 edges) · 3 trục (disposition, readLevel, validity)\nformReview (xử lý biến thể mã biểu mẫu khi đổi tên đơn vị)"]
        W3["3. Hybrid Weighted RRF (Không dùng CPU Reranker)\nDense Vector + BM25 giữ dấu + Exact số hiệu/mã mẫu\n-> Weighted RRF (Top-6..7) -> Đọc điều khoản cha (Postgres)"]
        W4["4. Deterministic Calculators\nGiờ chuẩn/vượt giờ · Ngày phép theo thâm niên\nĐịnh mức công tác phí từ slots"]

        PRE --> W1
        PRE --> W2
        PRE --> W3
        PRE --> W4
    end

    subgraph T2["Tier 2 — Domain-Guided Synthesis & Two-Stage Verification (Chế độ H1)"]
        CLG{"Clarify Gate | Python\nThiếu missing_facts bắt buộc?"}
        CLAR["Trả CLARIFY ngay qua SSE\n(0 Generator call)"]
        ASM["Domain Playbook Assembler | Laptop Python\nGhép rule của 1–2 domain vào prompt cố định:\n[Evidence Prefix] + [Playbook & Query]"]
        GEN["Domain Generator | GPU vLLM /no_think, 1 call\nSinh nháp kèm mã trích dẫn [unit_version_id]"]
        V1{"Stage 1: Python Rule & Validity Gate | Laptop < 10ms\nKiểm ID · số liệu · ngày · khóa 'hiện hành' nếu validity=unknown\nhoặc readLevel chưa full · loại reference khỏi căn cứ chính"}
        V2{"Stage 2: KV-Cached JSON Verifier | GPU vLLM\nDùng lại KV Prefix của [Evidence Prefix], <= 40 tok, ~0.35s"}
        OUT["Phát kết quả qua SSE\nANSWERED · PARTIAL (kèm cảnh báo + duties.receipt) · ABSTAINED"]

        CLG -->|"Có thiếu dữ kiện"| CLAR
        CLG -->|"Đủ dữ kiện"| ASM
        ASM --> GEN
        GEN --> V1
        V1 -->|"Hợp lệ"| V2
        V1 -->|"Sai ID/số liệu (còn hạn mức)"| GEN
        V2 -->|"Đạt"| OUT
        V2 -->|"Còn lỗi nhận định (còn hạn mức)"| GEN
        V2 -->|"Hết hạn mức"| OUT
    end

    SUP -->|"route: retrieve (single_qa / multi_part)"| PRE
    W1 --> CLG
    W2 --> CLG
    W3 --> CLG
    W4 --> CLG
    V2 -.->|"Thiếu căn cứ / dẫn chiếu chéo (RETRIEVE_MORE, max 1)"| PRE
```

### Nguyên tắc tối ưu cho 1 GPU Local LLM

1. **Một instance `vLLM` duy nhất, bỏ hoàn toàn Rule Gate bằng Regex:** 100% câu hỏi đi thẳng vào `Supervisor Node` (cùng 1 model 7B/8B trên GPU T4 16GB bản AWQ hoặc L4 24GB bản FP16, bật `--enable-prefix-caching`, `/no_think`, Guided JSON `<= 100 token`, tùy chọn `lora-router`). Tránh lỗi rẽ nhánh cứng kiểu Regex và không tốn thêm model phân loại riêng; câu chào hỏi/ngoài phạm vi/thiếu dữ kiện rõ ràng được rẽ nhánh trả ngay sau ~0,4–0,6s (0 truy xuất, 0 Generator).
2. **Triệt tiêu tool-calling loop qua tunnel:** `Supervisor` ở Tier 1 trích sẵn `slots` (`course_codes`, `doc_numbers`, số năm công tác, số ngày công tác...), sau đó toàn bộ worker Tier 3 chạy bất đồng bộ bằng `asyncio.gather` trên Laptop để đóng gói sẵn ngữ cảnh + kết quả tính toán cho Tier 2.
3. **Domain Playbook thay vì nhân đôi lượt gọi LLM:** Khi câu hỏi vắt ngang 2 domain (ví dụ `["academic", "finance"]`), chỉ ghép 2 đoạn playbook ngắn vào cùng 1 lượt gọi `Domain Generator`, không gọi tuần tự nhiều Domain Agent LLM.
4. **Tận dụng KV Prefix Caching cho Verifier:** Đặt `[Khối Căn cứ Evidence cố định]` ở đầu prompt của cả `Domain Generator` và `Stage 2 Verifier` để `vLLM` bỏ qua việc prefill lại toàn bộ văn bản pháp luật ở bước kiểm chứng.
5. **Multi-LoRA tùy chọn:** Nếu có tinh chỉnh adapter riêng cho từng vai trò (`lora-supervisor`, `lora-legal-raft` kiêm verifier), bật `--enable-lora` trên cùng 1 base model để đổi hành vi qua tham số `model` mà không tốn thêm thời gian nạp.
6. **Bỏ hoàn toàn CPU Reranker:** Mô hình Cross-Encoder lớn như `bge-reranker-v2-m3` (`568M`) chạy trên CPU Laptop tốn **3–6 giây** ngay cả với `k=7` do chi phí attention bậc hai `O(L²)` và batch padding theo tài liệu dài nhất. Thay vào đó, `Worker 3` dùng **Weighted RRF** (`Dense + BM25 giữ dấu + Exact + soft-boost domains/units`) lấy thẳng **Top-6..7** đẩy lên GPU `vLLM` (prefill dư ~800 token chỉ tốn thêm **~0,15s**) và để **`lora-legal-raft`** (đã train chống nhiễu) tự lọc đoạn sai.

---

## 2. Sơ đồ tuần tự & Ngân sách thời gian theo từng bước

```mermaid
sequenceDiagram
    autonumber
    actor Client as Web / Android APK
    participant API as FastAPI + LangGraph (Laptop)
    participant Stores as Neo4j / Hybrid Store / SQLite / Calculators (Laptop)
    participant LLM as vLLM Server (1 GPU Colab / Local)

    Client->>API: POST /conversations/{id}/messages (SSE mở sẵn)
    API-->>Client: SSE progress: "Đang phân tích câu hỏi..."

    API->>LLM: Supervisor call (/no_think, Guided JSON <= 100 tok, tùy chọn lora-router)
    LLM-->>API: route, standalone_q, domains[1..2], slots, sub_queries (~0.4–0.6s)

    alt route là greeting / out_of_scope / clarify sớm
        API-->>Client: SSE final: Phản hồi ngay (~0.4–0.6s, 0 truy xuất, 0 Generator)
    else route là retrieve (cần tra cứu)
        API-->>Client: SSE progress: "Đang tra cứu điều khoản & biểu mẫu..."
        par Chạy song song trên Laptop (~0.05–0.15s, 0 GPU)
            API->>Stores: 3 vai trò đơn vị (Issued/Published/Applied) + applicability + soft-boost
            API->>Stores: Neo4j 8 nhóm cạnh + 3 trục (disposition, readLevel, validity) + formReview
            API->>Stores: Dense + BM25 + Exact -> Weighted RRF (Top-6..7, 0 Reranker) -> Parent chunks
            API->>Stores: Deterministic Calculators (nếu đủ slots)
        end
        Stores-->>API: Evidence Pack + Validity Flags + duties.receipt + missing_facts

        alt Thiếu dữ kiện bắt buộc (missing_facts)
            API-->>Client: SSE final: CLARIFY (~0.6–0.9s tổng, 0 Generator call)
        else Đủ dữ kiện để trả lời
            API-->>Client: SSE progress: "Đang tổng hợp căn cứ..."
            API->>LLM: Domain Generator ([Evidence Prefix] + Playbook + Query, /no_think)
            LLM-->>API: Draft Answer kèm [unit_version_id] (~1.8–2.8s, 200–350 tok)

            API-->>Client: SSE progress: "Đang kiểm chứng căn cứ..."
            Note over API: Stage 1 Python Rule & Validity Gate (< 10ms: khóa 'hiện hành' nếu validity=unknown / readLevel chưa full, loại reference)
            API->>LLM: Stage 2 Verifier ([Cùng Evidence Prefix] + Draft, JSON <= 40 tok)
            LLM-->>API: {"ok": true, "bad_claims": []} (~0.30–0.45s nhờ Prefix Cache)

            API-->>Client: SSE final: ANSWERED / PARTIAL (kèm duties.receipt) / ABSTAINED
        end
    end
```

### Bảng ước tính thời gian tổng (End-to-End, chế độ `H1`)

| Kịch bản truy vấn | Số call vLLM | Tổng thời gian ước tính |
|---|---:|---:|
| **Chào hỏi / ngoài phạm vi / `CLARIFY` sớm** *(rẽ ngay từ Supervisor)* | 1 *(chỉ Supervisor)* | **~0,4 – 0,6 giây** |
| **Thiếu dữ kiện sau Prefetch (`CLARIFY`)** | 1 *(chỉ Supervisor)* | **~0,6 – 0,9 giây** |
| **Câu chuẩn qua đủ 3 tầng** *(1 hoặc 2 domain)* | 3 *(Supervisor + Generator + KV Verifier)* | **~2,7 – 4,0 giây** |
| **Câu khó cần sửa nhận định lỗi** *(retry tối đa 1 lần)* | 4–5 | **~5,0 – 7,0 giây** |

---

## 3. Ánh xạ 7 Domain (971 hồ sơ `in-scope`) vào 4 Nhóm Playbook & Bộ Tool Tier 3

Trong **971 hồ sơ `scope = "in"`** (bản `20/12/2026`), trung bình mỗi hồ sơ mang **2,15 chủ đề** và **418/971 hồ sơ (43,0%)** vắt ngang từ 2 domain trở lên (**333/971 = 34,3%** vắt ngang từ 2 nhóm Playbook trở lên). Do đó giữ **1 kho dữ liệu chung** (gắn đa nhãn `domains: list[str]` suy từ 31 `topics` sẵn có), và ánh xạ về **4 nhóm Playbook + Tool chuyên biệt**:

| Nhóm Playbook (Tier 2) | Các Domain con (trong 7 domain) | Hồ sơ đa nhãn / Chủ đề chính (trên 971 `in-scope`) | Tổng không trùng | Quy tắc Playbook & Bộ Tool Tier 3 tương ứng |
|---|---|---|---:|---|
| **1. `Academic & Workload`** | `academic` *(Đào tạo, học vụ, giờ giảng, bồi dưỡng, ĐBCL — topics `#12, #15, #17, #31`)* | `393` đa nhãn / `319` chính | **393** | • Tool: `course_catalog_lookup`, `teaching_norm_calc`, `graph_effect_tool`<br>• Rule: Phân định rõ thẩm quyền *Đơn vị quản lý học phần* vs *Đơn vị quản lý sinh viên* khi mở chéo `academic_cross`. |
| **2. `HR & Benefits`** | `hr` *(Nhân sự, BH, nghỉ — `#01–#04, #08–#11, #25`)* + `discipline` *(Kỷ luật, khiếu nại, ứng xử — `#22–#24`)* | `hr`: `164` / `133` chính · `discipline`: `75` / `46` chính | **218** | • Tool: `leave_allowance_calc`, `applicability_tool`<br>• Rule: Đọc `audit.applicability` để phân biệt *Viên chức* vs *LĐ hợp đồng*, thâm niên; không suy đoán mức hưởng nếu thiếu dữ kiện cá nhân. |
| **3. `Finance, Research & Asset`** | `finance` *(Lương, phụ cấp, thuế, thanh toán — `#05–#07, #19, #20`)* + `research_ext` *(KHCN, SHTT, công tác, quốc tế — `#13, #14, #16, #18`)* + `asset_ops` *(Mua sắm, tài sản, CNTT, thư viện, an toàn — `#21, #27, #28, #30`)* | `finance`: `219` / `120` chính · `research_ext`: `214` / `163` chính · `asset_ops`: `172` / `88` chính | **463** | • Tool: `expense_tax_calc`, `procedure_form_checklist` *(kéo đủ bước quy trình & biểu mẫu qua cạnh đồ thị, đối chiếu `formReview`)*<br>• Rule: Bắt buộc nêu định mức + chứng từ/biểu mẫu; không tự cắt bớt bước quy trình. |
| **4. `General & Governance`** | `governance` *(Tổ chức, văn thư, thẩm quyền ký — `#26, #29`)* | `286` đa nhãn / `102` chính | **286** | • Tool: `contact_unit_lookup` *(hoặc `0 direct tools` — tổng hợp thẳng từ Prefetch)*<br>• Rule: Nêu rõ đầu mối thẩm quyền theo căn cứ (`duties.receipt` / `implementation`); phân biệt đơn vị trong văn bản với gợi ý liên hệ. |

> **Ghi chú cân bằng nhóm:** Sau đợt mở rộng `catalog_expansion_2026_12_14` (+165 hồ sơ), nhóm 3 (`Finance, Research & Asset`) đã lên **463 hồ sơ** (chiếm 47,7% tập `in-scope`). Khi bổ sung tool tính quy đổi giờ NCKH / công bố riêng, có thể tách `Research & External` (**214 hồ sơ**) thành Playbook thứ 5 mà không cần thay đổi luồng `Supervisor`.

> **Chống lọc nhầm:** `domains[1..2]` từ `Supervisor` chỉ dùng để **soft-boost** điểm trong RRF khi truy xuất, **không** cắt cứng kho dữ liệu theo domain (trừ khi có yêu cầu kiểm soát quyền riêng theo từng đơn vị nếu áp dụng SRS phân quyền).

### 3.1. Bộ phân loại kiểm duyệt mới trong dataset (`20/12/2026`) và cách áp vào kiến trúc

Dữ liệu mới `CTU-pham-vi-dataset-nguon-thu-thap (1).html` bổ sung 5 trục phân loại quan trọng (`qaAudit`, `relationAudit`, `audit.*`) giúp Tier 3 và Stage 1 Verifier lọc và cảnh báo tất định bằng Python (0 tốn LLM call):

| Trục phân loại mới | Số liệu trên 971 hồ sơ `in-scope` | Nơi sử dụng trong Kiến trúc 3 Tầng | Quy tắc xử lý bắt buộc |
|---|---|---|---|
| **1. `audit.disposition`** *(quyết định lưu giữ)* | `keep`: **840** · `reference`: **131** *(ngoài `in-scope` có thêm 48 `reference`, 0 `pending_verify`, 0 `propose_remove`)* | Tier 3 `Worker 2` + Tier 2 `Stage 1 Gate` | Không dùng hồ sơ `reference` làm căn cứ chính để kết luận quyền lợi/nghĩa vụ; chỉ trích dẫn tham khảo kèm nhãn rõ ràng. |
| **2. `audit.validity.status`** *(hiệu lực)* | `unknown`: **694** · `active`: **86** · `replaced`: **74** · `expired`: **60** · `partial`: **55** · `future`: **2** | Tier 3 `Worker 2` + Tier 2 `Stage 1 Gate` | **Khóa tự động kết luận khẳng định "quy định hiện hành"** với hồ sơ `unknown` (theo nguyên tắc `readinessVerdict`); bắt buộc hạ về `PARTIAL`/cảnh báo đối chiếu hiệu lực kèm `duties.receipt`. |
| **3. `audit.readLevel` & `sourceCredibility`** | `screened`: **388** · `partial`: **292** · `full`: **189** · `identity`: **98** · `link`: **4** · Credibility cấp 1: **308**, cấp 2: **651**, cấp 3: **6**, cấp 4: **5**, cấp 5: **1** | Tier 3 `Worker 2` & `Worker 3` + Tier 2 `Stage 1 Gate` | Ưu tiên nguồn cấp 1–2; nếu hồ sơ chưa đọc toàn văn (`readLevel != "full"`), chỉ kết luận trong phạm vi phần đã đọc và gắn cảnh báo giới hạn đọc. |
| **4. 3 trục đơn vị & `audit.applicability`** | **140 đơn vị** thuộc 8 nhóm `ORG_GROUPS` *(57 Khoa, 24 Bộ môn, 14 Trung tâm, 13 Văn phòng, 9 Phòng chức năng, 7 Trường, 2 Viện...)* | Tier 3 `Worker 1` + Tier 2 `Playbook Assembler` | Tách rõ **Issued** (có khớp `formerNames` khi đổi tên), **Published** (`sourceIds`) và **Applied** (`audit.units`); rút `employment`, `positions`, `conditions` và đầu mối `duties.receipt` / `implementation`. |
| **5. 8 nhóm cạnh quan hệ & `formReview`** | **1.167 cạnh** *(455 Căn cứ, 268 Dẫn chiếu, 114 VB gốc biểu mẫu, 68 Thay thế, 56 Sửa đổi/bổ sung, 44 Biểu mẫu sử dụng, 26 Dẫn chiếu điều khoản, 20 Chuyển tiếp...)* | Tier 3 `Worker 2` (`Neo4j`) | Phân nhóm theo `classifyTopicEdgeGroup` (`amended-by`, `replaces`, `consolidated`, `basis-of`, `guides`, `forms-procs`, `citations`, `other-related`). Đọc `formReview` (`catalogCode` vs `officeLead`) để không gộp nhầm biến thể biểu mẫu khi phòng ban đổi tên (vd. `03b/TC-TT` vs `03b/KHTC-TT`). |

---

## 4. So sánh: Kiến trúc 3-Tier cũ (API LLM) vs. Bản tối ưu Local 1-GPU

| Tiêu chí | Kiến trúc cũ (`CTU-Chat` — API LLM) | Bản mới (Local 1-GPU `vLLM` + Laptop) |
|---|---|---|
| **Hạ tầng suy luận** | Gọi Cloud API song song, tách model lớn/nhỏ thoải mái | 1 instance `vLLM` duy nhất trên 1 GPU (`--enable-prefix-caching`, tùy chọn `--enable-lora`) |
| **Thứ tự Tier 2 ↔ Tier 3** | Nhánh `Academic` nhảy thẳng vào Tier 2 rồi tự gọi Cypher/Tool (ReAct loop) | **Đẩy toàn bộ Tier 3 chạy trước bằng `asyncio.gather` trên Laptop** từ `slots` của Tier 1 |
| **Xử lý câu hỏi đa domain** | Chọn 1 nhánh `d*` (hoặc fan-out nhiều API call song song) | Gắn đa nhãn `domains[1..2]`, **ghép Domain Playbook vào 1 lượt `Generator`** |
| **Kiểm chứng (`Verifier`)** | Không tách riêng bước KV-cached `H1` | **2 lớp:** Python Rule Verifier (`< 10ms`) + Short JSON Verifier tái sử dụng KV Prefix (`~0.35s`) |
| **Độ trễ khứ hồi qua tunnel** | Chấp nhận được trên Cloud API tốc độ cao | Triệt tiêu vòng lặp tool-call thừa; câu chuẩn **~2,7 – 4,2s**, câu `CLARIFY` **< 0,8s** |

---

## 5. Chiến lược Huấn luyện: Role/Task LoRA (Không tách LoRA theo Domain)

Khuyến nghị **train theo vai trò xử lý (Role/Task LoRA)** thay vì train nhiều mảnh LoRA riêng theo từng domain. Cấu hình chuẩn chỉ cần **2 mảnh LoRA cốt lõi** chạy chung trên 1 base model 7B/8B (`vLLM --enable-lora --enable-prefix-caching`), khớp nguyên tắc *"chỉ fine-tune hành vi, không fine-tune tri thức"* trong [MODEL_SERVING.md §7](../MODEL_SERVING.md#7-kag-rag-fine-tuning-và-lora).

### 5.1. Vì sao không train 4–7 mảnh LoRA theo từng Domain?

1. **`vLLM` chỉ gắn được 1 LoRA adapter cho mỗi request sinh văn bản:** Trong 971 hồ sơ `in-scope` có tới **43,0% (418/971)** hồ sơ vắt ngang `>= 2` domain. Khi câu hỏi liên quan nhiều domain (ví dụ vừa hỏi định mức giờ giảng `academic`, vừa hỏi thanh toán vượt giờ `finance`), không thể gắn đồng thời `lora-academic` và `lora-finance` trong 1 lượt sinh — muốn dùng cả hai buộc phải gọi LLM nhiều lần, phá vỡ tối ưu độ trễ.
2. **Rủi ro học thuộc số liệu/định mức cũ vào trọng số:** Hiện có **694/971 hồ sơ** đang ở trạng thái `validity = unknown` và quy chế còn cập nhật dần. Nếu chia nhỏ văn bản theo domain để train riêng, LoRA dễ ghi nhớ con số cũ và gây ảo giác khi Neo4j cập nhật bản mới.
3. **Loãng dữ liệu huấn luyện:** Kỹ năng đọc điều khoản, chống nhiễu, tôn trọng hiệu lực và trích dẫn `[unit_version_id]` giống nhau ~90% giữa 7 domain. Gom toàn bộ vào 1 adapter giúp mô hình học trên tập mẫu lớn và đa dạng hơn nhiều; khác biệt nghiệp vụ từng domain đưa vào **Domain Playbook** trong prompt.

### 5.2. Hai mảnh LoRA cốt lõi trên cùng 1 Base Model 7B/8B

| Adapter | Tầng phục vụ | Cỡ dữ liệu gợi ý | Hành vi huấn luyện trọng tâm (không học thuộc luật) |
|---|---|---:|---|
| **`lora-supervisor`** | Tier 1 (`Supervisor Node`) | **~1.000 – 1.500 mẫu** JSON ngắn (`/no_think`) | • Hiểu viết tắt và tên đơn vị cũ/mới của CTU (`140` đơn vị + `formerNames`, mã học phần `TN001`, `CT101`...).<br>• Viết lại câu hỏi nối tiếp (`standalone_q`) giữ đúng ngữ cảnh hội thoại.<br>• Phân loại `route` (`greeting` \| `out_of_scope` \| `clarify` \| `retrieve`), gán đa nhãn `domains[1..2]`, tách `sub_queries` và trích `slots`.<br>• Xuất **100% JSON hợp lệ** theo Guided Schema (kể cả câu chào hỏi lồng câu hỏi thật và câu gài vượt quyền). |
| **`lora-legal-raft`** | Tier 2 (`Domain Generator` + tùy chọn `Stage 2 Verifier`) | **~1.800 – 3.000 mẫu** RAFT *(dùng chung cả 7 domain)* | • **Chống nhiễu (RAFT Distractor Resistance):** Mỗi mẫu trộn 2–3 đoạn nhiễu (cùng tên quy trình nhưng khác đơn vị, hoặc đã `replaced`/`expired`) để dạy model chỉ bám căn cứ khớp đối tượng và còn hiệu lực.<br>• **Tuân thủ Playbook động:** Đọc hiểu 1–2 `Domain Playbook` ghép trong prompt (phân định thẩm quyền *đơn vị quản lý học phần* vs *đơn vị quản lý sinh viên*, giữ đủ bước quy trình và cặp mã biểu mẫu `catalogCode` / `officeLead`).<br>• **Tuân thủ 3 trục kiểm duyệt (`20/12/2026`):** Khi thấy `validity=unknown`, `readLevel != full`, hoặc `disposition=reference` thì tự hạ giọng `PARTIAL`, nêu rõ giới hạn đọc và dẫn đầu mối `duties.receipt` — không khẳng định bừa là "quy định hiện hành".<br>• Gắn mã trích dẫn cứng `[unit_version_id]` sau từng nhận định để `Stage 1 Python Verifier` kiểm trong `< 10ms`. |

### 5.3. Quyết định chốt hạng mục huấn luyện (Đã bỏ CPU Reranker & Fine-tune Embedding)

**Chốt chính thức chỉ train đúng 2 mảnh LoRA trên cùng 1 Base Model 7B/8B (`vLLM --enable-lora --enable-prefix-caching`):**

1. **`lora-supervisor` (Tier 1):** Routing JSON ngắn (`/no_think`), viết lại câu nối tiếp, gán `domains[1..2]`, tách `sub_queries` và trích `slots`.
2. **`lora-legal-raft` (Tier 2 — Multi-task):** Sinh câu trả lời chống nhiễu từ Top-6..7 Weighted RRF + **gộp luôn ~400–500 mẫu `Stage 2 Verifier`** (NLI JSON `<= 40 tok`, sinh mẫu âm tự động từ chính tập RAFT bằng script đảo con số, đảo đối tượng *Viên chức* ↔ *Hợp đồng*, hoặc khẳng định "hiện hành" trên văn bản `unknown`). Không phát sinh adapter thứ 3 trong VRAM, giữ Stage 2 chạy ổn định `~0,35s` cho chế độ `H1`.

| Hạng mục bị loại bỏ | Lý do chốt không làm |
|---|---|
| **Fine-tune / chạy CPU `Reranker` (`bge-reranker-v2-m3`)** | Cross-Encoder `568M` chạy CPU tốn **3–6 giây** ngay cả với `k=7` (attention `O(L²)` + batch padding theo tài liệu dài nhất), trong khi đẩy thẳng Top-6..7 qua GPU `vLLM` prefill chỉ thêm **~0,15s** và bản thân `lora-legal-raft` đã được train chống nhiễu (RAFT). *(Chỉ xem xét lại nếu sau này chuyển Reranker sang chạy GPU FP16 với chunk ngắn `<= 256 tok`.)* |
| **Fine-tune `Embedding` (`bge-m3`)** | Theo [MODEL_SERVING.md §2](../MODEL_SERVING.md#2-model-provider-abstraction), mỗi lần đổi model embedding phải **nhúng lại toàn bộ kho và dựng lại `Graph Release` mới từ đầu**, rất tốn công khi 971 hồ sơ vẫn đang chuẩn hóa dần. |

---

## 6. Phân loại câu hỏi, Xử lý Edge Cases & Định vị Hybrid Multi-Agent

### 6.1. Bộ phân loại câu hỏi xuất từ `Supervisor Node` (`lora-supervisor`)

Mỗi lượt hỏi đi thẳng vào `Supervisor Node` và trả về **1 JSON ngắn (`<= 100 token`)** gồm **4 `route` cấp cao** để rẽ nhánh luồng, và **6 `query_type`** (chia theo *nhiệm vụ xử lý*, khớp nguyên tắc `F-01` trong [AI_PIPELINE.md §3.1](../AI_PIPELINE.md#31-router)) khi `route == "retrieve"`:

#### A. 4 `route` cấp cao (rẽ nhánh luồng)

| `route` | Ý nghĩa | Đường đi & Độ trễ |
|---|---|---|
| `greeting_meta` | Chào hỏi, hỏi năng lực / phạm vi trợ lý | `Fast SSE Reply` (~0,4–0,6s · 0 truy xuất · 0 Generator) |
| `out_of_scope` | Ngoài phạm vi CTU/pháp lý hoặc đòi dữ liệu cá nhân mật | `Fast SSE Reply` từ chối lịch sự (~0,4–0,6s) |
| `clarify_early` | Câu quá mơ hồ ngay từ đầu, không đủ dữ kiện để truy xuất | `Fast SSE Reply` hỏi lại (~0,4–0,6s) |
| `retrieve` | Cần tra cứu kho 971 hồ sơ (`in-scope`) | Đi xuống **Tier 3 → Tier 2** |

#### B. 6 `query_type` khi `route == "retrieve"`

| `query_type` | Nhiệm vụ xử lý | Thành phần Tier 3 ưu tiên |
|---|---|---|
| `exact_lookup` | Tra đích danh số hiệu văn bản / điều khoản / trích nguyên văn | `W3` Exact + `W2` Neo4j đọc đúng node |
| `rights_conditions` | Quyền lợi, nghĩa vụ, đối tượng áp dụng, điều kiện hưởng | `W1` `audit.applicability` + `W3` Hybrid RRF |
| `norm_calculation` | Định mức, số ngày phép, mức chi, quy đổi giờ cần tính toán | `W3` Deterministic `Calculators` + căn cứ định mức |
| `procedure_form` | Quy trình từng bước, hồ sơ, biểu mẫu, phòng tiếp nhận | `W2` cạnh `Procedure`/`Form` + `formReview` + `duties.receipt` |
| `temporal_validity` | Hiệu lực, sửa đổi, thay thế, chuyển tiếp, so sánh bản cũ/mới | `W2` `LegalEffect` + `audit.validity.status` theo `as_of` |
| `multi_part_cross` | Câu hỏi nhiều vế hoặc vắt ngang 2–3 domain | Tách `sub_queries` → `W3` bắn song song Top-3/vế |

> **2 cờ ngữ cảnh hội thoại đi kèm:** `is_followup` *(đã rewrite từ lịch sử hay chưa)* và `reset_context` *(phát hiện đổi chủ đề đột ngột để xóa `slots` cũ)*. Khác biệt với `domains[1..2]` (7 domain chủ đề dùng để soft-boost RRF và chọn Playbook): **`route` + `query_type` quyết định cách chạy, còn `domains` quyết định ưu tiên kho & Playbook.**

### 6.2. Xử lý các Edge Cases trọng yếu

1. **Hội thoại nối tiếp cần Rewrite (`Multi-turn`) & Đổi chủ đề đột ngột:**
   - **`01 · Chat API & Session`** chỉ gửi lên `02` tối đa **2–3 lượt gần nhất + `user_facts` + `summary`** (không bê cả lịch sử dài gây tốn token prefill).
   - **`02 · Supervisor Node`** viết lại câu cụt thành `standalone_q` độc lập, cập nhật đúng `slot` thay đổi (vd. *"Thế còn lao động hợp đồng thì sao?"* → giữ `tham_nien_nam = 12`, đổi `employment = "employee"` — hoặc ghi đè hồ sơ nếu người dùng hỏi thay đồng nghiệp).
   - **Ca bẫy đổi chủ đề đột ngột:** Nếu lượt sau chuyển hẳn sang chủ đề khác (vd. đang hỏi nghỉ phép chuyển sang hỏi *"Mẫu 03b nộp phòng nào?"*), `02` bật `reset_context = true` để **xóa `slots` cũ**, tránh nhiễu truy xuất. *(Khi tạo tập train `lora-supervisor`, dành ~10–15% mẫu cho kịch bản đổi chủ đề đột ngột này.)*
   - **Nguyên tắc chống ảo giác:** Tier 3 luôn truy xuất lại từ `standalone_q`/`sub_queries` trên văn bản gốc; **không bao giờ** dùng câu trả lời cũ ở lượt trước làm căn cứ.

2. **Câu hỏi Cross-Domain (vắt ngang 2–3 mảng cùng lúc):**
   - Ví dụ: *"Tôi dạy vượt giờ và có 1 bài báo Q1, quy đổi giờ và thủ tục thanh toán nộp mẫu gì?"* (`academic` + `research_ext` + `finance`).
   - **`02 · Supervisor Node`** gán `query_type = "multi_part_cross"`, gán đa nhãn `domains` và tách thành các `sub_queries` độc lập theo từng vế ngay trong cùng 1 JSON.
   - **`W3` (Laptop)** bắn song song (`asyncio.gather`) từng `sub_query`, mỗi vế lấy riêng **Top-3** *(soft-boost theo domain của vế đó, không khóa cứng kho)* → gộp khử trùng thành **Top-6..8** đoạn đủ mặt các vế, tránh một vế lớn nuốt sạch kết quả của vế còn lại.
   - **`04 · Playbook & Stage 1`** đóng khung căn cứ theo từng vế (`[VẾ 1]`, `[VẾ 2]`, `[VẾ 3]`), ghép Playbook tương ứng vào **1 prompt duy nhất** và cho phép trả **`PARTIAL` theo từng vế** (vế đủ căn cứ thì kết luận kèm `[unit_version_id]`, vế thiếu hoặc dính `validity = unknown` thì cảnh báo rõ + gắn `duties.receipt`).
   - **`05 · Generator & Verifier`** sinh và kiểm chứng trong **1 lượt Generator + 1 lượt KV Verifier** (không nhân đôi Domain Agent LLM).

3. **Vòng lặp Agentic `RETRIEVE_MORE (max 1)`:**
   - Khi `04` hoặc `05` phát hiện thiếu căn cứ ở một vế hoặc gặp dẫn chiếu chéo trong văn bản vừa tìm được (vd. *"mức chi thực hiện theo Quy chế chi tiêu nội bộ"* nhưng chưa có trang đó trong Top-7), hệ thống **bắn ngược tối đa 1 truy vấn bổ sung về Tier 3 (`W2`/`W3`)** rồi tổng hợp lại.
   - Khoảng **80%** câu hỏi đủ căn cứ ngay lượt đầu vẫn hoàn tất trong **~2,7 – 4,0 giây**; chỉ ~15–20% câu khó mới kích hoạt vòng lặp này.

### 6.3. Định vị kiến trúc: `Hybrid Multi-Agent`

Kiến trúc này được định vị chuẩn là **Hybrid Multi-Agent Architecture** *(mô hình **`Supervisor – Parallel Deterministic Specialists – Generator/Critic`**)* áp dụng kỹ thuật **Model-Sharing Multi-Agent** (1 base model + 2 LoRA + KV Prefix Cache):

| Vai trò Agent | Thành phần trên sơ đồ | Loại tác tử | Trách nhiệm chính |
|---|---|---|---|
| **Supervisor / Planner Agent** | `02 · Supervisor Node` (`lora-supervisor`) | LLM Agent | Rẽ nhánh (`4 route`), phân loại nhiệm vụ (`6 query_type`), rewrite hội thoại, tách `sub_queries` và trích `slots` |
| **Specialist Worker Agents** | `W1`, `W2`, `W3` (Laptop) | Deterministic Tool Agents | Chạy song song trên 3 nguồn/công cụ chuyên biệt (Đơn vị & quyền · Neo4j & 3 trục audit · Weighted RRF & Calculator) |
| **Synthesis Agent (Generator)** | `04` (Playbook) + `05` (`lora-legal-raft`) | LLM Agent | Tổng hợp theo từng vế, chống nhiễu (RAFT), gắn `[unit_version_id]` |
| **Critic / Verifier Agent** | `04` (Stage 1 Python) + `05` (Stage 2 NLI) | Hybrid Rule + LLM Critic | Soi ID/số liệu/hiệu lực, bác bỏ & ép viết lại, hoặc kích hoạt `RETRIEVE_MORE (max 1)` |

> **Lý do không dùng 7 LLM Agent tự do trò chuyện với nhau:** Miền pháp lý đòi hỏi kiểm hiệu lực, số liệu và quyền sử dụng **tất định 100%** (code thay LLM để triệt tiêu ảo giác), đồng thời ràng buộc **1 GPU Local (`ADR-0001`)** khiến mô hình chia sẻ trọng số 2 LoRA + KV Prefix Cache giữ được trọn vẹn hành vi Multi-Agent mà độ trễ vẫn dưới 4 giây.
