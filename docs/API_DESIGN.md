# Thiết kế API

Trạng thái: **DRAFT** · Nhãn trạng thái theo [README](../README.md#quy-ước-trạng-thái-quyết-định).

Toàn bộ tài liệu là PROPOSED trừ khi ghi khác. Tên endpoint là minh họa cho ranh giới và hợp đồng, chưa phải đặc tả cuối.

## 1. Ranh giới API

```mermaid
flowchart LR
    M["Mobile App"] -->|"Public API<br/>REST + SSE"| GW["Reverse proxy<br/>TLS"]
    W["Web App"] -->|"Public API<br/>REST + SSE"| GW
    GW --> BE["Tiến trình API<br/>(module backend + module AI)"]
    BE -->|"bảng job PostgreSQL"| KB["Builder worker"]
```

Module AI chạy chung tiến trình với module backend ([ADR-0004](adr/0004-hai-tien-trinh-ung-dung.md)); KG Builder là tiến trình riêng, không có endpoint public.

| Giao tiếp | Bên gọi | Bên phục vụ | Lộ ra ngoài? |
|---|---|---|---|
| Public API | Mobile, Web | Module backend | Có, qua reverse proxy và TLS |
| AI interface (Python, trong tiến trình) | Module backend | Module AI | Không |
| Job Builder (bảng job) | Module backend | Builder worker | Không |

Client không bao giờ gọi trực tiếp AI Service, Builder, Neo4j hoặc model server.

## 2. Quy ước chung

| Mục | Đề xuất |
|---|---|
| Tiền tố và phiên bản | `/api/v1/...`; thay đổi phá vỡ tương thích thì tăng phiên bản |
| Định dạng | JSON, UTF-8; thời gian theo ISO 8601 có múi giờ; ngày pháp lý (`as_of`) dạng `YYYY-MM-DD` |
| Xác thực | Access token ngắn hạn và refresh token có thu hồi; chi tiết ở [SECURITY.md](SECURITY.md#2-xác-thực) |
| Lỗi | Problem Details theo [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457) với `type`, `title`, `status`, `detail`, `request_id` |
| Phân trang | Cursor-based cho danh sách hội thoại, tin nhắn, audit |
| Idempotency | Header `Idempotency-Key` khi gửi câu hỏi, tránh tạo hai lượt khi mạng chập chờn |
| Tài liệu | OpenAPI sinh từ FastAPI |
| Rate limit | Theo người dùng và IP. Trả `429` kèm `Retry-After`. Riêng `POST /auth/logout` miễn hạn mức tài khoản để có thể thu hồi phiên, vẫn áp dụng hạn mức IP và kiểm tra CSRF. |
| Truy vết | `request_id` trả về ở mọi phản hồi, truyền xuống AI Service |

## 3. Nhóm endpoint của Public API

| Nhóm | Ví dụ | Vai trò |
|---|---|---|
| Xác thực | `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout` | Tất cả |
| Tài khoản | `GET /me`, `POST /me/terms`, `PATCH /me/preferences`, `POST /me/password` | Tất cả |
| Long-term Memory | `GET /me/memories`, `DELETE /me/memories/{id}`, `DELETE /me/memories` | Tất cả (memory của chính mình); không API bật/tắt ghi nhớ |
| Xuất hội thoại | `GET /me/conversations/export` (hoặc theo `conversation_id`) | Chủ sở hữu |
| Hội thoại | `GET/POST /conversations`, `PATCH/DELETE /conversations/{id}` | USER, LEGAL_OFFICER, ADMIN (hội thoại của chính mình) |
| Hỏi đáp | `POST /conversations/{id}/messages` → trả `run_id`; `GET /runs/{id}/events` (SSE); `POST /runs/{id}/cancel` | Như trên |
| Trả lời hỏi lại | `POST /runs/{id}/clarification` | Như trên |
| Phản hồi | `POST /messages/{id}/feedback` | Như trên |
| Xem nguồn, tra cứu | `GET /documents?q=`, `GET /documents/{doc_id}`, `GET /documents/{doc_id}/units/{unit_path}?as_of=` | Tất cả; mọi văn bản đã phát hành, không phân quyền theo văn bản ([ADR-0002](adr/0002-khong-phan-quyen-van-ban.md)) |
| Nghiệp vụ pháp chế | Quản lý văn bản, metadata, phiên bản, hiệu lực, quan hệ; danh sách phản hồi; xem trước snapshot hoặc release; kiểm tra nội dung | LEGAL_OFFICER, ADMIN |
| Quản trị | Người dùng, vai trò, đơn vị; build, release, kích hoạt, rollback; cấu hình model profile; audit; giám sát | ADMIN |

Web và Mobile dùng chung Public API, AI Agent, tài khoản, lịch sử hội thoại và Memory (CONFIRMED, C-12, J-02). Đồng bộ khi mở hoặc tải lại; không có kênh đẩy cập nhật theo người dùng. APK lấy địa chỉ Backend từ cấu hình, không gắn cứng trong gói. Quyền chức năng tuân theo ma trận ở [FUNCTIONAL_DESIGN.md §2](FUNCTIONAL_DESIGN.md#2-phân-quyền) và [SECURITY.md §3](SECURITY.md#3-phân-quyền); endpoint xác nhận và kích hoạt release theo quy trình ở [FUNCTIONAL_DESIGN.md §2.2](FUNCTIONAL_DESIGN.md#22-quyền-phê-duyệt-nghiệp-vụ). Endpoint upload văn bản phụ thuộc cách tiếp nhận dữ liệu (TBD, xem [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md#b-dataset-và-tiếp-nhận-dữ-liệu)).

## 4. Hợp đồng streaming

### 4.1. Lựa chọn giao thức

Đề xuất dùng **Server-Sent Events (SSE)** cho kết quả hỏi đáp:

- Luồng chủ yếu một chiều (server → client); thao tác ngược (hủy, trả lời hỏi lại) dùng REST.
- Chạy trên HTTP thông thường, dễ đi qua reverse proxy; có cơ chế `Last-Event-ID` để nối lại ([WHATWG HTML – Server-sent events](https://html.spec.whatwg.org/multipage/server-sent-events.html)).
- FastAPI trả SSE bằng `StreamingResponse` hoặc thư viện SSE.

`EventSource` của trình duyệt không gửi header `Authorization`. Web và Mobile dùng chung codebase nên đều đọc SSE bằng `fetch` streaming.

### 4.2. Vòng đời một lượt hỏi

```mermaid
sequenceDiagram
    participant C as Client
    participant B as Backend
    participant A as AI Service
    C->>B: POST /conversations/{id}/messages (Idempotency-Key)
    B->>B: Kiểm quyền, lưu tin nhắn, tạo run
    B-->>C: 202 {run_id}
    C->>B: GET /runs/{run_id}/events (SSE)
    B->>A: start_run (interface Python trong tiến trình, user_context)
    A-->>B: sự kiện progress (trong lúc truy xuất, sinh, kiểm chứng)
    A-->>B: sự kiện answer.delta, citations (chỉ nội dung đã kiểm chứng)
    B-->>C: SSE + lưu tạm sự kiện
    alt Mất kết nối
        C->>B: GET /runs/{run_id}/events (Last-Event-ID)
        B-->>C: Phát lại sự kiện sau ID đó
    end
    A-->>B: run.completed
    B->>B: Lưu câu trả lời, trích dẫn, release_id
    B-->>C: run.completed
```

Run tiếp tục ở phía server khi client mất kết nối. Lưu sự kiện SSE (CONFIRMED, spec MVP):

- Backend chỉ lưu tạm sự kiện của run để client kết nối lại bằng `Last-Event-ID`: trong vòng đời run và một khoảng ngắn sau `run.completed`. Không lưu dài hạn ([MEMORY §10](MEMORY.md#10-thời-hạn-lưu-trữ-và-dọn-dữ-liệu)).
- Mất kết nối không làm chạy lại run.
- Run đã hoàn thành: client lấy kết quả từ tin nhắn, trích dẫn và trạng thái đã lưu, không qua phát lại sự kiện.
- Độ dài khoảng giữ tạm là tham số cấu hình, chọn khi viết mã.

### 4.3. Các loại sự kiện

| Sự kiện | Khi nào | Dữ liệu chính |
|---|---|---|
| `run.started` | Bắt đầu | `run_id`, `release_id` |
| `progress` | Chuyển giai đoạn | `stage`: understanding, retrieving, checking_validity, generating, verifying; thông điệp ngắn cho người dùng. Không chứa nội dung pháp lý |
| `clarify` | Cần dữ kiện | Câu hỏi, các lựa chọn gợi ý nếu có, dữ kiện còn thiếu |
| `answer.delta` | Có nội dung **đã đạt kiểm chứng** | Đoạn văn bản, `segment_id`, `claim_ids` liên quan |
| `citations` | Gắn trích dẫn cho đoạn đã kiểm chứng | Danh sách trích dẫn (xem §5) |
| `run.completed` | Kết thúc | `status`: ANSWERED, PARTIAL, CLARIFY, ABSTAINED, UNAVAILABLE; `abstain_reason`; hướng dẫn liên hệ nếu có |
| `error` | Lỗi không phục hồi | Problem Details |
| `heartbeat` | Định kỳ | Giữ kết nối qua proxy |

Mỗi sự kiện có `id` tăng dần trong run để dùng `Last-Event-ID`. Ví dụ:

```text
id: 7
event: answer.delta
data: {"run_id":"r_123","segment_id":"s2","claim_ids":["c2"],"text":"Thời hạn nộp hồ sơ là ..."}
```

Ràng buộc (CONFIRMED): server không gửi nội dung pháp lý chưa đạt kiểm chứng, và không có sự kiện thu hồi hay thay thế nội dung đã gửi. Nội dung trong `answer.delta` là cuối cùng; client chỉ nối thêm. MVP dùng H1 (CONFIRMED, F-04, [AI_PIPELINE.md §7.3](AI_PIPELINE.md#73-phương-án-hiển-thị)): `answer.delta` chỉ được gửi sau khi **toàn bộ** câu trả lời đạt kiểm chứng, có thể chia thành nhiều sự kiện. Nếu sau này thực nghiệm H3, hợp đồng sự kiện giữ nguyên.

## 5. Mô hình dữ liệu câu trả lời

```json
{
  "message_id": "m_456",
  "status": "PARTIAL",
  "as_of": "2026-12-11",
  "release_id": "rel_2026_12_01",
  "assumptions": ["Người hỏi là giảng viên cơ hữu (theo hồ sơ tài khoản)"],
  "blocks": [
    {"type": "conclusion", "text": "...", "claim_ids": ["c1"]},
    {"type": "point", "text": "...", "claim_ids": ["c2"]},
    {"type": "unsupported", "text": "Chưa tìm thấy căn cứ về ..."},
    {"type": "contact", "text": "Đề nghị liên hệ đơn vị ... để được hướng dẫn", "claim_ids": ["c3"]}
  ],
  "citations": [
    {
      "claim_id": "c2",
      "document": {"doc_id": "...", "number": "...", "title": "...", "issuer": "..."},
      "unit_path": "Điều 5 > Khoản 2",
      "version": {"valid_from": "...", "valid_to": null},
      "quote": "Nguyên văn đoạn trích",
      "source_ref": "đường dẫn tới màn hình xem nguồn"
    }
  ]
}
```

Định danh và cấu trúc `unit_path` phụ thuộc dataset (TBD). Trích dẫn do hệ thống tạo từ evidence đã kiểm, không lấy từ văn bản LLM sinh.

## 6. Giao tiếp nội bộ

### 6.1. Module backend ↔ module AI (interface Python)

| Thao tác | Mô tả |
|---|---|
| `start_run` | Tạo run; tham số gồm câu hỏi, `conversation_id`/`thread_id`, `user_context`, `as_of` (nếu có); trả luồng sự kiện để module backend phát SSE |
| `resume_run` | Tiếp tục sau `clarify` |
| `cancel_run` | Hủy |
| `delete_thread` | Xóa checkpoint khi người dùng xóa hội thoại |
| `health` | Trạng thái model server, Neo4j, embedding |

`user_context` do module backend tạo từ phiên đăng nhập và truyền trong tiến trình; không nhận từ client ([SECURITY.md §4](SECURITY.md#4-ngữ-cảnh-người-dùng-gửi-sang-ai-service)).

### 6.2. Module backend ↔ Builder worker

Builder không có HTTP API. Module backend ghi job vào bảng job PostgreSQL; Builder lấy job (`SELECT … FOR UPDATE SKIP LOCKED`), cập nhật trạng thái, báo cáo kiểm tra và diff vào registry. Kích hoạt và rollback release là thao tác của module backend trên registry (chỉ ADMIN, release phải ở `Approved`), không cần Builder. Chi tiết vòng đời ở [KG_BUILDER.md](KG_BUILDER.md).

## 7. TBD

- Endpoint tiếp nhận và quản lý văn bản (phụ thuộc dataset, B-06).
