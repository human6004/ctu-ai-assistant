# Kiến trúc tổng thể

Trạng thái: **DRAFT** · Nhãn trạng thái theo [README](../README.md#quy-ước-trạng-thái-quyết-định). Toàn bộ kiến trúc trong tài liệu này là **PROPOSED** trừ khi ghi khác.

Tài liệu chỉ mô tả kiến trúc, công nghệ và thành phần của hệ thống CTU AI Assistant. Công nghệ cụ thể chưa được chốt (xem [TECH_STACK.md](TECH_STACK.md)).

## 1. Nguyên tắc kiến trúc

| ID | Nguyên tắc | Trạng thái |
|---|---|---|
| P1 | **Hai luồng tách biệt.** Luồng hỏi đáp chỉ đọc tri thức đã phát hành; luồng xây dựng đồ thị ghi vào đích staging và phát hành release. Hai luồng chỉ gặp nhau ở Graph Release đã xác minh. | PROPOSED |
| P2 | **Local-first.** Local model là chế độ chạy chính; API model chỉ để test luồng với bộ dữ liệu thử nghiệm riêng được phép gửi ra ngoài, chọn bằng cấu hình ([ADR-0001](adr/0001-hai-che-do-mo-hinh.md)). Không tự động fallback sang cloud. | CONFIRMED |
| P3 | **Modular monolith trước, tách dịch vụ khi có lý do.** Chỉ tách thành tiến trình riêng khi khác ngôn ngữ, khác đặc tính tài nguyên hoặc khác ranh giới bảo mật. | PROPOSED |
| P4 | **LLM không là nguồn sự thật.** Kết luận pháp lý phải ánh xạ về căn cứ đã đọc lại nguyên văn; điều kiện xác định được kiểm bằng quy tắc. | PROPOSED |
| P5 | **Agent chỉ đọc.** Agent và công cụ hỏi đáp không có quyền ghi đồ thị, không sinh Cypher tự do. | PROPOSED |
| P6 | ~~Phân quyền trước khi truy xuất.~~ Bỏ: không phân quyền theo từng văn bản ([ADR-0002](adr/0002-khong-phan-quyen-van-ban.md)). | — |
| P7 | **Một nguồn chuẩn cho mỗi loại dữ liệu.** Mỗi loại dữ liệu có đúng một nơi được ghi gốc; các nơi khác là bản chiếu dẫn xuất. | PROPOSED |
| P8 | **Lỗi hạ tầng khác thiếu căn cứ.** Dịch vụ lỗi trả `UNAVAILABLE`, không bao giờ trả "không có quy định". | PROPOSED |
| P9 | **Chỉ hiển thị nội dung đã kiểm chứng.** Không hiển thị kết luận pháp lý chưa kiểm chứng rồi sửa lại sau; trong lúc xử lý chỉ hiển thị tiến trình. | CONFIRMED (cách triển khai: xem [AI_PIPELINE.md §7](AI_PIPELINE.md#7-kiểm-chứng-và-hiển-thị-câu-trả-lời)) |

## 2. Ý tưởng kế thừa và điểm mới

Nguồn ý tưởng: báo cáo V6 và gói thiết kế TARGET V2 của dự án tham khảo (xem [REFERENCES.md](REFERENCES.md)). Phần này chỉ ghi các **ý tưởng thiết kế** được dùng trong hệ thống mới; framework, thư viện và thành phần của dự án tham khảo mà hệ thống mới không dùng không được liệt kê. Phân loại là **nhận định** của tài liệu này.

### 2.1. Ý tưởng kế thừa

| Ý tưởng | Áp dụng cho CTU |
|---|---|
| Tách luồng hỏi đáp và luồng xây dựng đồ thị | Giữ nguyên nguyên tắc (P1). |
| LangGraph điều phối: Conversation State, Router, Planner, Specialist subgraph | Giữ cấu trúc; tập Specialist theo nghiệp vụ CTU. |
| Đường trực tiếp cho câu đơn giản; vòng lập lại kế hoạch có giới hạn | Giữ nguyên. |
| Hybrid Retrieval: Exact, Vector, BM25/Full-text, Graph Traversal, RRF; đọc lại nguyên văn | Bổ sung bộ lọc thời gian ngay trong kênh. |
| Evidence ledger theo nhận định; Legal Rules; Citation Verification | Nhóm quy tắc hiệu lực, phạm vi áp dụng, thẩm quyền. |
| GraphPlan, ghi node trước quan hệ, readback barrier, GraphLock, Graph Release bất biến | Hiện thực lại trong Native Knowledge Graph Builder do dự án tự xây dựng (xem §2.3). |
| Typed contract: `EvidenceItem`, `Claim`, `AnswerResult`, `GraphReleaseDescriptor` | Mở rộng trường thời gian và phạm vi áp dụng. |
| Trạng thái `CLARIFY`, `ABSTAINED`, `UNAVAILABLE`; không hiển thị chain-of-thought | Bổ sung `PARTIAL`. |

### 2.2. Điểm mới của hệ thống

| Điểm mới | Lý do | Trạng thái |
|---|---|---|
| Mô hình phiên bản ở mức điều khoản (`LegalUnit`/`LegalUnitVersion`), `DocumentVersion` là mở rộng không bắt buộc ([KNOWLEDGE_GRAPH §3.1](KNOWLEDGE_GRAPH.md#31-mô-hình-phiên-bản-ưu-tiên-mức-điều-khoản)) | Không mất lịch sử; truy vấn đúng phiên bản tại `as_of` | CONFIRMED (nguyên tắc khái niệm) |
| Tác động pháp lý dạng node `LegalEffect` và `TransitionRule` | Lưu ngày áp dụng, phạm vi tác động (toàn văn bản hay một khoản), điều khoản gây tác động; xử lý chuyển tiếp | PROPOSED |
| Hai trục thời gian: thời gian hiệu lực trong đồ thị, thời gian hệ thống sử dụng tri thức theo Graph Release; mỗi lượt cố định `release_id` ([DATABASE_DESIGN §4](DATABASE_DESIGN.md)) | Trả lời được "vào ngày X, hệ thống đã dựa trên dữ liệu nào" khi điều tra phản hồi sai | CONFIRMED (E-07) |
| Cơ cấu tổ chức, chức năng nhiệm vụ, đối tượng và điều kiện áp dụng, quy trình nghiệp vụ | Câu hỏi của cán bộ phụ thuộc đơn vị, chức danh, loại hợp đồng; cần hướng dẫn quy trình và đơn vị có thẩm quyền | CONFIRMED (yêu cầu), PROPOSED (mô hình) |
| Decision Policy xác định, có version, kiểm thử được | Minh bạch, dễ giải thích trong luận văn | PROPOSED |
| Chỉ hiển thị nội dung đã kiểm chứng; MVP kiểm chứng toàn bộ rồi mới gửi (H1); kiểm nhận định trước rồi diễn đạt (H3) là thực nghiệm; kiểm chứng theo từng đoạn (H2) ngoài phạm vi luận văn | Không hiển thị rồi sửa sau (P9) | CONFIRMED (nguyên tắc, H1 cho MVP, F-04), EXPERIMENTAL (H3) |
| Short-term và Long-term Memory tự động, đồng bộ giữa web và mobile | Hội thoại nhiều lượt; LTM theo danh sách loại được phép | CONFIRMED (12/12/2026) |
| Model Provider Abstraction, model profile theo vai trò; kiểm soát đồng thời ở tầng suy luận | Local-first, API model để test luồng; GPU là tài nguyên dùng chung | CONFIRMED (local-first), PROPOSED (cơ chế) |
| Chiến lược Graph Release phù hợp Neo4j Community: R1', hai instance, instance rảnh tắt khi không dùng | Community chỉ có một database người dùng | CONFIRMED ([ADR-0005](adr/0005-release-hai-instance-neo4j.md)) |
| Ba vai trò USER, LEGAL_OFFICER, ADMIN; web và mobile cho USER | Theo yêu cầu | CONFIRMED |

### 2.3. Thành phần tự xây dựng

Định hướng (CONFIRMED): **Native Knowledge Graph Builder, Schema Manager, GraphPlan, Native Writer, Verification và Graph Release** là các thành phần do dự án tự xây dựng. Thiết kế chi tiết của từng thành phần là PROPOSED, xem [KG_BUILDER.md](KG_BUILDER.md).

## 3. Sơ đồ tổng thể

```mermaid
flowchart TB
    subgraph CLIENTS["Clients"]
        MOB["Mobile App<br/>(USER, LEGAL_OFFICER, ADMIN:<br/>hỏi đáp, tra cứu)"]
        WEB["Web App<br/>(hỏi đáp, tra cứu cho mọi vai trò;<br/>pháp chế, quản trị theo vai trò)"]
    end

    RP["Reverse Proxy<br/>TLS, mạng nội bộ CTU"]

    subgraph APP["Module backend (tiến trình API)"]
        AUTH["Auth & RBAC"]
        CONV["Conversations<br/>& SSE gateway"]
        DOCM["Document Management"]
        MEMAPI["Memory management API"]
        ADM["Admin: users, org,<br/>model config, releases"]
        AUD["Audit"]
        JOBS["Job dispatch"]
    end

    subgraph AI["Module AI (tiến trình API, LangGraph)"]
        LG["LangGraph runtime<br/>Router, Planner, Specialists"]
        TOOLS["Tool layer (read-only)<br/>Retrieval, Legal Rules, Verifier"]
        MPA["Model Provider Abstraction"]
    end

    subgraph BUILDER["Native KG Builder (Python worker)"]
        BLD["Schema Manager → GraphPlan →<br/>Native Writer → Verification → Graph Release"]
    end

    subgraph SERVING["Local Model Serving"]
        LLM["LLM server<br/>(engine: TBD)"]
        EMB["Embedding & Reranker server"]
    end

    subgraph DATA["Data"]
        PG[("PostgreSQL<br/>nghiệp vụ, hội thoại,<br/>checkpoint, memory, audit, jobs")]
        NEO[("Neo4j<br/>Graph Release đang phục vụ<br/>+ staging")]
        FS[("File Storage<br/>tệp gốc, snapshot dataset")]
    end

    EXT["Dataset (phụ thuộc bên ngoài)"]
    OBS["Monitoring<br/>logs, metrics, traces"]
    EVAL["Evaluation harness (offline)"]

    MOB --> RP
    WEB --> RP
    RP --> APP
    CONV -- "gọi trong tiến trình" --> LG
    LG --> TOOLS
    TOOLS -- "read-only" --> NEO
    LG --> MPA --> LLM
    TOOLS --> MPA
    MPA --> EMB
    LG -- "checkpoint, store" --> PG
    APP --> PG
    DOCM --> FS
    JOBS -- "job queue" --> BLD
    EXT --> BLD
    BLD -- "write (staging)" --> NEO
    BLD --> FS
    BLD --> PG
    BLD --> EMB
    EVAL --> LG
    APP -.-> OBS
    AI -.-> OBS
    BUILDER -.-> OBS
    SERVING -.-> OBS
```

Backend dùng Python/FastAPI (CONFIRMED, [ADR-0003](adr/0003-backend-python-fastapi.md)). Module backend và module AI chạy chung tiến trình API; Builder là tiến trình riêng (CONFIRMED, [ADR-0004](adr/0004-hai-tien-trinh-ung-dung.md)). Trong tài liệu, "AI Service" chỉ module AI.

## 4. Thành phần và trách nhiệm

| Thành phần | Trách nhiệm | Không làm | Tài liệu chính |
|---|---|---|---|
| Mobile App | Hỏi đáp, lịch sử, xem căn cứ, tra cứu văn bản, quản lý memory | Không gọi trực tiếp AI Service; không có chức năng quản lý văn bản và quản trị (CONFIRMED, [SCOPE §1](SCOPE.md#1-người-dùng)) | [FUNCTIONAL_DESIGN](FUNCTIONAL_DESIGN.md) |
| Web App | Một website duy nhất: hỏi đáp và tra cứu tương đương Mobile App cho mọi vai trò; khu vực pháp chế và quản trị hiển thị theo vai trò (PROPOSED) | Không truy cập database trực tiếp | [FUNCTIONAL_DESIGN](FUNCTIONAL_DESIGN.md) |
| Application Backend | Cổng API duy nhất cho client; xác thực, phân quyền, quản lý người dùng, đơn vị, hội thoại, memory, văn bản (metadata, tệp), cấu hình, audit; chuyển tiếp streaming; điều phối job | Không chứa logic AI, không truy vấn Neo4j | [API_DESIGN](API_DESIGN.md), [TECH_STACK](TECH_STACK.md) |
| AI Service | Chạy LangGraph cho từng lượt hỏi; retrieval, legal rules, kiểm chứng, sinh câu trả lời; runtime của Short-term và Long-term Memory | Không ghi đồ thị; không xác thực người dùng cuối (nhận `user_context` từ module backend trong cùng tiến trình); không đọc bảng tài khoản | [AI_PIPELINE](AI_PIPELINE.md), [MEMORY](MEMORY.md) |
| Conversation Memory | Short-term Memory (checkpoint, tóm tắt) và Long-term Memory trong PostgreSQL; dùng chung cho web và mobile | Không là căn cứ pháp lý | [MEMORY](MEMORY.md) |
| Document Management | Lưu tệp gốc, metadata, trạng thái quy trình kiểm tra của văn bản | Không parse văn bản trong giai đoạn này (TBD theo dataset) | [DATABASE_DESIGN](DATABASE_DESIGN.md) |
| Knowledge Graph | Lưu release đã phát hành: cấu trúc văn bản, phiên bản, hiệu lực, quan hệ, tổ chức, đối tượng, quy trình, vector và full-text index | Không lưu dữ liệu cá nhân, hội thoại, memory | [KNOWLEDGE_GRAPH](KNOWLEDGE_GRAPH.md) |
| Native KG Builder | Tiếp nhận dữ liệu đã chuẩn bị; Schema Manager, GraphPlan, entity resolution, embedding, Native Writer, Verification, Graph Release | Không trả lời câu hỏi; không ghi release đang phục vụ | [KG_BUILDER](KG_BUILDER.md) |
| Local Model Serving | Phục vụ LLM, embedding, reranker qua API nội bộ | Không chứa logic nghiệp vụ | [MODEL_SERVING](MODEL_SERVING.md) |
| PostgreSQL, File Storage | Lưu trữ bền vững | — | [DATABASE_DESIGN](DATABASE_DESIGN.md) |
| Evaluation | Chạy đánh giá offline trên release cố định. Công cụ đánh giá và benchmark DEFERRED; MVP chỉ chuẩn bị interface và vết run để tích hợp sau | Không dùng hội thoại phát sinh trên hệ thống và Memory cá nhân (G-05) | [EVALUATION](EVALUATION.md) |
| Monitoring & Deployment | Log, metric, trace, health check, sao lưu, triển khai | — | [DEPLOYMENT](DEPLOYMENT.md), [PERFORMANCE](PERFORMANCE.md) |

**Tiến trình triển khai:** API (module backend và module AI), Builder worker, LLM server, embedding, PostgreSQL, Neo4j, reverse proxy. API và Builder chung một codebase Python, khác entrypoint và khác cấu hình kết nối (CONFIRMED, [ADR-0004](adr/0004-hai-tien-trinh-ung-dung.md)).

## 5. Luồng chính

### 5.1. Luồng hỏi đáp

```mermaid
sequenceDiagram
    participant C as Client (Web/Mobile)
    participant B as Backend
    participant A as AI Service (LangGraph)
    participant N as Neo4j (release active)
    participant M as LLM server (local)
    C->>B: POST tin nhắn (access token)
    B->>B: xác thực, phân quyền, rate limit, lưu tin nhắn
    B->>A: start_run trong tiến trình + user_context (định danh, đơn vị, chức danh)
    A->>A: load checkpoint và memory, hiểu câu hỏi, route
    A-->>B: sự kiện progress (chỉ tiến trình)
    A->>N: retrieval có bộ lọc thời gian
    A->>M: sinh câu trả lời (structured output)
    A->>A: kiểm chứng nội dung, trích dẫn, điều kiện áp dụng
    A-->>B: sự kiện answer.delta (chỉ nội dung đã kiểm chứng), citations, run.completed
    B-->>C: SSE
    B->>B: lưu câu trả lời, trích dẫn, release_id, trạng thái
```

### 5.2. Luồng văn bản đến release

```mermaid
flowchart LR
    LO["LEGAL_OFFICER hoặc ADMIN:<br/>upload, metadata, tác động"] --> DM["Document Management<br/>(PostgreSQL + File Storage)"]
    DS["Dataset đã chuẩn bị<br/>(phụ thuộc bên ngoài)"] --> SNAP["Snapshot bất biến<br/>(hash)"]
    DM -. "TBD: cách đồng bộ<br/>với dataset" .-> SNAP
    SNAP --> BLD["Native KG Builder"]
    BLD --> STG["Neo4j staging"]
    STG --> VER["Verification tự động"]
    VER --> APR["Xác nhận nội dung<br/>(LEGAL_OFFICER hoặc ADMIN)"]
    APR --> ACT["Kích hoạt release<br/>(ADMIN)"]
    ACT --> SERVE["AI Service đọc release active"]
```

Câu hỏi then chốt còn mở: văn bản tải lên hệ thống trở thành dữ liệu có cấu trúc (điều, khoản, quan hệ) bằng cách nào. Điều này phụ thuộc pipeline dataset và là `TBD` (xem [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md#b-dataset-và-tiếp-nhận-dữ-liệu)). Người xác nhận và người kích hoạt release: [FUNCTIONAL_DESIGN.md §2.2](FUNCTIONAL_DESIGN.md#22-quyền-phê-duyệt-nghiệp-vụ) (CONFIRMED).

## 6. Ranh giới dữ liệu và nguồn chuẩn

PROPOSED, chi tiết ở [DATABASE_DESIGN.md](DATABASE_DESIGN.md#2-nguồn-chuẩn-của-từng-loại-dữ-liệu).

| Loại dữ liệu | Nguồn chuẩn | Bản dẫn xuất |
|---|---|---|
| Tài khoản, vai trò, đơn vị (để phân quyền) | PostgreSQL | Ngữ cảnh người dùng gửi sang AI Service |
| Hội thoại hiển thị cho người dùng | PostgreSQL (bảng nghiệp vụ) | Checkpoint LangGraph (có thể dọn dẹp) |
| Long-term Memory | PostgreSQL | — |
| Tệp gốc văn bản | File Storage | — |
| Metadata quản lý văn bản, trạng thái kiểm tra | PostgreSQL | Thuộc tính trên node trong release |
| Nội dung pháp lý có cấu trúc | Snapshot dữ liệu đã chuẩn bị (định dạng TBD) | Neo4j release |
| Cơ cấu tổ chức dùng trong đồ thị pháp lý | Dataset và văn bản đã xác minh (CONFIRMED, B-08); PostgreSQL giữ bản chiếu và thông tin vận hành | Node `Organization` trong release |
| Graph Release descriptor | PostgreSQL | — |

Nguyên tắc: **Neo4j không bao giờ được sửa tay.** Mọi thay đổi pháp lý đi qua snapshot mới và Builder.

## 7. Ứng viên ADR

Các phương án sau cần được thảo luận bằng `grill-me` trước khi ghi ADR:

1. ~~Ngôn ngữ Application Backend~~: đã quyết, [ADR-0003](adr/0003-backend-python-fastapi.md).
2. ~~Số tiến trình ứng dụng~~: đã quyết, [ADR-0004](adr/0004-hai-tien-trinh-ung-dung.md).
3. PostgreSQL làm nguồn chuẩn nghiệp vụ, checkpoint và memory.
4. Neo4j làm kho Graph Release, đồng thời là vector index và full-text index.
5. Mô hình phiên bản FRBR và `LegalEffect` dạng node.
6. ~~Chiến lược Graph Release trên Neo4j Community~~: đã quyết, [ADR-0005](adr/0005-release-hai-instance-neo4j.md).
7. Decision Policy xác định.
8. ~~Phương pháp kiểm chứng trước khi hiển thị~~: đã quyết H1 cho MVP (F-04, [AI_PIPELINE §7.3](AI_PIPELINE.md#73-phương-án-hiển-thị)).
9. ~~Phân quyền văn bản tại retrieval.~~ Đã quyết: không phân quyền theo văn bản ([ADR-0002](adr/0002-khong-phan-quyen-van-ban.md)).
10. SSE cho streaming từ backend đến client.
11. Inference engine cho production.
12. ~~Công nghệ web và mobile~~: đã quyết React + TypeScript (Vite) và Capacitor (D-05, D-07, [TECH_STACK §6–7](TECH_STACK.md#6-web)).
13. ~~Cơ chế Long-term Memory~~ — đã chốt: tự động, danh sách loại được phép ([MEMORY §6](MEMORY.md#6-long-term-memory)).

## 8. Rủi ro kiến trúc chính

Danh sách đầy đủ ở [OPEN_QUESTIONS.md §K](OPEN_QUESTIONS.md#k-rủi-ro-và-mâu-thuẫn).

| Rủi ro | Ảnh hưởng | Giảm thiểu đề xuất |
|---|---|---|
| Phần cứng của trường không đủ cho mô hình đủ chất lượng tiếng Việt | Chất lượng trả lời thấp hoặc độ trễ cao | Đo sớm; model profile theo vai trò; dùng mô hình nhỏ cho router; quantization |
| Dataset chưa chốt định dạng | Builder và KG schema phải chờ | Thiết kế hợp đồng tiếp nhận khái niệm; adapter tách biệt |
| Tác động pháp lý trong văn bản CTU không được ghi rõ hoặc không có văn bản hợp nhất | Khó dựng phiên bản theo thời gian | Khai báo tác động trên giao diện quản lý văn bản; hệ thống cảnh báo khi không chắc |
| Kiểm chứng trước khi hiển thị làm tăng thời gian chờ nội dung đầu tiên | Trải nghiệm kém | Hiển thị tiến trình; đường trực tiếp; thực nghiệm H3 so với H1 (F-04) |
| Agent nhiều bước tăng độ trễ trên GPU local | Trải nghiệm kém | Đường trực tiếp; hạn mức; đo P95 theo nhóm câu hỏi |
