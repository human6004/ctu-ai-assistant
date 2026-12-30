# Nghiên cứu công nghệ

Trạng thái: **DRAFT** · Nhãn trạng thái theo [README](../README.md#quy-ước-trạng-thái-quyết-định).

> Công nghệ trong tài liệu này **chưa được chốt**, trừ các mục ghi CONFIRMED. Phiên bản thư viện cụ thể chỉ được chọn sau spike tương thích ở giai đoạn triển khai.

## 1. Tiêu chí đánh giá

Mỗi lựa chọn được xét theo: hiệu năng; khả năng bảo trì; hệ sinh thái thư viện cho đúng bài toán; độ phức tạp; tài nguyên phần cứng; **thời gian thực hiện luận văn**; chất lượng tài liệu chính thức; mức ổn định khi tích hợp.

## 2. Tổng hợp đề xuất

| Thành phần | Đề xuất | Phương án thay thế | Trạng thái |
|---|---|---|---|
| Application Backend | Python + FastAPI ([ADR-0003](adr/0003-backend-python-fastapi.md)) | — | CONFIRMED |
| AI Service (module AI) | Python + LangGraph, chung tiến trình FastAPI với backend ([ADR-0004](adr/0004-hai-tien-trinh-ung-dung.md)) | — (LangGraph chỉ có Python và JS) | CONFIRMED |
| KG Builder | Python + Neo4j Python Driver chính thức | — | PROPOSED |
| Knowledge Graph | Neo4j Community | — | CONFIRMED (D-02) |
| Database nghiệp vụ, memory | PostgreSQL | — | PROPOSED |
| File Storage | Filesystem (volume Docker), đường dẫn và hash trong PostgreSQL, truy cập qua interface lưu trữ | MinIO/S3 khi cần nhiều máy | CONFIRMED (D-06) |
| Web (một website, hiển thị theo vai trò) | React + TypeScript (Vite) | — | CONFIRMED (D-07) |
| Mobile | Đóng gói web bằng Capacitor | — | CONFIRMED (D-05) |
| Model serving | Luận văn: vLLM trên Colab Pro, Ollama dự phòng; embedding chạy CPU trên laptop ([MODEL_SERVING.md](MODEL_SERVING.md)) | Production: vLLM hoặc llama.cpp server theo hạ tầng | CONFIRMED (luận văn), TBD (production), DEFERRED (model id, F-02) |
| Job queue | Bảng job trong PostgreSQL (`SELECT … FOR UPDATE SKIP LOCKED`) | Redis + worker library | PROPOSED |
| Observability | Luận văn: log có cấu trúc, vết run trong PostgreSQL, trang quản trị ([PERFORMANCE §6](PERFORMANCE.md#6-đo-lường)). Triển khai tại trường: OpenTelemetry + Prometheus + Grafana, Langfuse | — | CONFIRMED (luận văn) |
| Triển khai | Docker Compose trên máy chủ của trường | Kubernetes | PROPOSED |

## 3. Application Backend: Rust hay không?

### 3.1. So sánh

| Tiêu chí | Rust + Axum | Python + FastAPI |
|---|---|---|
| Hiệu năng, bộ nhớ | Rất tốt; không GC; phù hợp nhiều kết nối SSE dài | Đủ cho quy mô trường; GIL không là nút thắt với I/O async |
| An toàn | Kiểu chặt, an toàn bộ nhớ, ít lỗi runtime | Kiểu động, cần kỷ luật kiểm thử |
| Hệ sinh thái cho phần việc của backend (auth, DB, HTTP, SSE, OpenAPI) | Đủ: `axum`, `tower`, `sqlx`, `argon2`, `jsonwebtoken`, `utoipa`, `tracing` | Rất đầy đủ |
| Hệ sinh thái AI, Neo4j | Hạn chế: driver Neo4j cho Rust (`neo4rs`) thuộc Neo4j Labs, còn là work in progress và chỉ hỗ trợ một số phiên bản Bolt | Chính thức, đầy đủ |
| Đường học | Dốc (ownership, lifetime, async) | Thấp |
| Thời gian luận văn | Rủi ro nếu phạm vi Rust rộng | Nhanh nhất; cùng ngôn ngữ với AI Service |
| Giá trị học thuật | Có điểm nhấn kỹ thuật | Bình thường |

Nguồn: tài liệu `axum` ([docs.rs](https://docs.rs/axum/latest/axum/response/sse/index.html)) có hỗ trợ SSE sẵn; README của [`neo4rs`](https://github.com/neo4j-labs/neo4rs) ghi rõ driver đang phát triển và giới hạn phiên bản Bolt.

### 3.2. Quyết định

CONFIRMED (11/12/2026, [ADR-0003](adr/0003-backend-python-fastapi.md)): **Python/FastAPI**. Với 1–5 người dùng đồng thời, lợi ích hiệu năng của Rust không đo được, còn chi phí hai ngôn ngữ đe dọa tiến độ.

Phạm vi của backend giữ nguyên:

- Auth, RBAC, quản lý người dùng, đơn vị, hội thoại, metadata văn bản, upload, audit, cấu hình, job dispatch.
- Cổng streaming: nhận luồng sự kiện từ module AI (trong tiến trình) và phát SSE cho client, xử lý hủy khi client ngắt kết nối.
- **Không** chứa logic AI, **không** truy vấn Neo4j.

## 4. AI Service và KG Builder: Python

- **LangGraph** là framework điều phối theo đồ thị trạng thái, có checkpointer, store, interrupt và subgraph ([LangGraph docs](https://docs.langchain.com/oss/python/langgraph/persistence)). LangGraph được yêu cầu nêu rõ cho tầng điều phối agent.
- **FastAPI** là ứng dụng chung của module backend và module AI; hỗ trợ async, streaming response, Pydantic cho typed contract.
- **Neo4j Python Driver** chính thức cho truy vấn có tham số và giao dịch ([Neo4j Python Manual](https://neo4j.com/docs/python-manual/current/transactions/)).
- **Pydantic** định nghĩa contract (`EvidenceItem`, `Claim`, `AnswerResult`, `GraphPlan`) và JSON Schema cho structured output của LLM.
- Thư viện xử lý tiếng Việt cho BM25 (tách từ): `underthesea`, `pyvi` hoặc VnCoreNLP là ứng viên — EXPERIMENTAL.

Không dùng LangChain abstraction ở những chỗ không cần; LangGraph có thể dùng độc lập với LangChain chains (PROPOSED).

## 5. Cơ sở dữ liệu

### 5.1. PostgreSQL

Dùng cho dữ liệu nghiệp vụ, hội thoại, audit, job, metadata văn bản và **LangGraph persistence**: `AsyncPostgresSaver` cho checkpoint (Short-term Memory), `PostgresStore` theo namespace người dùng cho Long-term Memory (CONFIRMED, G-03) ([LangGraph Persistence](https://docs.langchain.com/oss/python/langgraph/persistence), [Stores](https://docs.langchain.com/oss/python/langgraph/stores)). Mã hóa nội dung nhạy cảm bằng `cryptography`. Schema tách riêng theo chủ sở hữu (ví dụ `app`, `ai`).

### 5.2. Neo4j

Lưu Graph Release, kèm vector index và full-text index ([Vector indexes](https://neo4j.com/docs/cypher-manual/25/indexes/semantic-indexes/vector-indexes/), [Full-text indexes](https://neo4j.com/docs/cypher-manual/25/indexes/semantic-indexes/full-text-indexes/)).

Điểm cần quyết định:

| Vấn đề | Community Edition | Enterprise Edition |
|---|---|---|
| Số database người dùng | Đúng một | Không giới hạn |
| Sao lưu | Chỉ offline dump/load (dừng database) | Online backup |
| RBAC chi tiết trong database | Không | Có |
| Giấy phép | GPLv3 | Thương mại (có chương trình cho giáo dục/startup — cần kiểm tra) |

Nguồn: [Neo4j Operations Manual — Introduction](https://neo4j.com/docs/operations-manual/current/introduction/), [Database administration](https://neo4j.com/docs/operations-manual/current/database-administration/), [Backup planning](https://neo4j.com/docs/operations-manual/current/backup-restore/planning/).

Hệ quả cho release management: xem [KG_BUILDER.md §6](KG_BUILDER.md#6-chiến-lược-graph-release).

### 5.3. Vì sao không thêm search engine riêng

OpenSearch hoặc Elasticsearch cho BM25 tiếng Việt tốt hơn về analyzer, nhưng thêm một dịch vụ nặng và thêm một bản sao dữ liệu cần đồng bộ với release. MVP dùng Neo4j full-text với cấu hình đã chốt: tách âm tiết, giữ dấu, không lọc từ dừng (CONFIRMED, F-06). Chỉ thêm search engine nếu thực nghiệm cho thấy BM25 trong Neo4j không đạt (EXPERIMENTAL).

## 6. Web

USER dùng website để hỏi đáp và tra cứu (CONFIRMED). Định hướng (PROPOSED): một website duy nhất, hiển thị chức năng theo vai trò; quản lý văn bản và quản trị chỉ thực hiện trên web.

Công nghệ frontend (CONFIRMED 11/12/2026, D-07): **React + TypeScript, build bằng Vite**, một codebase web responsive. Yêu cầu: hiển thị streaming SSE, Markdown và thẻ trích dẫn; route theo vai trò; xác thực bằng cookie HttpOnly và chống CSRF ([SECURITY.md](SECURITY.md)); dùng type và API client sinh từ OpenAPI của FastAPI. Thư viện UI, Markdown, state cụ thể chọn khi triển khai; thư viện vẽ đồ thị cho màn hình quan hệ pháp lý là Could-have.

## 7. Mobile

Công nghệ mobile (CONFIRMED 11/12/2026, D-05): **đóng gói codebase web bằng Capacitor** thành app Android. iOS là hướng mở rộng sau (CONFIRMED 12/12/2026, J-02). Một codebase cho hai kênh; màn hình chat và tra cứu không cần giao diện native.

Web và Mobile đều là kênh sử dụng chính thức (CONFIRMED, J-02). Cùng Backend API, AI Agent, tài khoản, lịch sử hội thoại và Memory. Chức năng hỏi đáp và trải nghiệm tương đương nhau.

Phân phối (CONFIRMED, J-02):

- Android đóng gói APK, cài trực tiếp. Chưa phát hành trên CH Play hoặc App Store.
- Địa chỉ Backend là cấu hình (biến môi trường lúc build hoặc mục trong Cài đặt), không gắn cứng `localhost` hay địa chỉ IP vào APK.
- Ký ứng dụng và cập nhật phiên bản xử lý ở giai đoạn triển khai.

Lưu ý khi triển khai:

- App Capacitor chạy trong WebView khác origin với backend, nên không dựa vào cookie như web. Lưu refresh token bằng plugin kho bảo mật (Keychain, Keystore) theo [SECURITY §2](SECURITY.md#2-xác-thực).
- SSE nhận bằng `fetch` streaming để gửi được header xác thực (`EventSource` không gửi header tùy ý).
- Chức năng quản lý văn bản và quản trị ẩn trên mobile.

## 8. Công cụ phát triển

| Nhu cầu | Ứng viên |
|---|---|
| Contract API | OpenAPI sinh từ FastAPI; sinh client cho web và mobile |
| Migration PostgreSQL | Alembic (ứng viên) |
| Kiểm thử Python | `pytest`; testcontainers cho PostgreSQL và Neo4j |
| Chất lượng mã | `ruff`, `mypy`; ESLint |
| CI | GitHub Actions: lint, `pytest`, `docker build`, Dependabot, `pip-audit`, `npm audit`. Không CD. Không chạy LLM lớn trong workflow thường (J-04) |
| Tracing LLM | Luận văn: vết run trong PostgreSQL. Sau này: Langfuse self-host ([Langfuse self-hosting](https://langfuse.com/self-hosting)) — EXPERIMENTAL |
