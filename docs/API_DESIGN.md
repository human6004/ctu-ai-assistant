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
| Idempotency | Header `Idempotency-Key` bắt buộc cho cả hai POST ở §4.2 |
| Tài liệu | OpenAPI sinh từ FastAPI |
| Rate limit | Theo người dùng và IP. Trả `429` kèm `Retry-After`. Riêng `POST /auth/logout` miễn hạn mức tài khoản để có thể thu hồi phiên, vẫn áp dụng hạn mức IP và kiểm tra CSRF. |
| Truy vết | `request_id` trả về ở mọi phản hồi, truyền xuống AI Service |

### Kênh Android trong Ticket 30

[ADR-0007](adr/0007-phien-android.md) dùng lại các tuyến dưới `/api/v1`. Plugin HTTPS gửi `X-CTU-Client: android`, không gửi Origin hoặc cookie trên `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `GET /me/session-key`. Refresh token xoay trong header `X-CTU-Refresh`, không nằm trong JSON hay header CORS được phép đọc. Đăng xuất và cấp khóa trên Android đều bắt buộc Bearer và X-CTU-Refresh cùng phiên. Tiền tố kênh là một phần của giá trị được băm.

WebView gửi Bearer, nhãn Android và Origin `https://ctu.localhost` cho hồ sơ cá nhân, hội thoại, run và đối soát. Chỉ các tuyến này nhận CORS của ứng dụng. Không gửi cookie, không theo redirect. SSE tiếp tục dùng `Last-Event-ID` và hai POST giữ `Idempotency-Key`. Nhãn kênh không thay thế xác thực. Giao thức cookie và CSRF của Web giữ nguyên.

## 3. Nhóm endpoint của Public API

| Nhóm | Ví dụ | Vai trò |
|---|---|---|
| Xác thực | `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout` | Tất cả |
| Tài khoản | `GET /me`, `POST /me/terms`, `PATCH /me/preferences`, `POST /me/password` | Tất cả |
| Long-term Memory | `GET /me/memories`, `DELETE /me/memories/{id}`, `DELETE /me/memories` | Tất cả (memory của chính mình); không API bật/tắt ghi nhớ |
| Xuất hội thoại | `GET /me/conversations/export` (hoặc theo `conversation_id`) | Chủ sở hữu |
| Hội thoại | `GET/POST /conversations`, `PATCH/DELETE /conversations/{id}` | USER, LEGAL_OFFICER, ADMIN (hội thoại của chính mình) |
| Hỏi đáp | `GET /requests/reconcile`, `POST /conversations/{id}/messages` → trả `run_id`, `GET /runs/{id}`, `GET /runs/{id}/events` (SSE), `POST /runs/{id}/cancel` | Như trên |
| Trả lời hỏi lại | `POST /runs/{id}/clarification` | Như trên |
| Phản hồi | `POST /messages/{id}/feedback` | Như trên |
| Xem nguồn, tra cứu | `GET /documents?q=`, `GET /documents/{doc_id}`, `GET /documents/{doc_id}/units/{unit_path}?as_of=` | Tất cả; mọi văn bản đã phát hành, không phân quyền theo văn bản ([ADR-0002](adr/0002-khong-phan-quyen-van-ban.md)) |
| Nghiệp vụ pháp chế | Quản lý văn bản, metadata, phiên bản, hiệu lực, quan hệ; danh sách phản hồi; xem trước snapshot hoặc release; kiểm tra nội dung | LEGAL_OFFICER, ADMIN |
| Quản trị | Người dùng, vai trò, đơn vị; build, release, kích hoạt, rollback; cấu hình model profile; audit; giám sát | ADMIN |

Web và Mobile dùng chung Public API, AI Agent, tài khoản, lịch sử hội thoại và Memory (CONFIRMED, C-12, J-02). Đồng bộ khi mở hoặc tải lại; không có kênh đẩy cập nhật theo người dùng. APK lấy địa chỉ Backend từ cấu hình, không gắn cứng trong gói. Quyền chức năng tuân theo ma trận ở [FUNCTIONAL_DESIGN.md §2](FUNCTIONAL_DESIGN.md#2-phân-quyền) và [SECURITY.md §3](SECURITY.md#3-phân-quyền); endpoint xác nhận và kích hoạt release theo quy trình ở [FUNCTIONAL_DESIGN.md §2.2](FUNCTIONAL_DESIGN.md#22-quyền-phê-duyệt-nghiệp-vụ). Endpoint upload văn bản phụ thuộc cách tiếp nhận dữ liệu (TBD, xem [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md#b-dataset-và-tiếp-nhận-dữ-liệu)).

### Tài khoản và phiên đã tích hợp ở Ticket 29

Các đường dẫn dưới đây dùng tiền tố `/api/v1`. Kiểu đầy đủ nằm trong OpenAPI sinh từ FastAPI.

| Phương thức và tuyến | Phạm vi, dữ liệu |
|---|---|
| GET /me | Hồ sơ chính chủ kèm `login_session_id`, `version`, `unit`, `position`, `form_of_address` |
| GET /me/units | Danh sách đơn vị tài khoản, mỗi mục có `account_only=true` |
| PATCH /me/preferences | Chủ tài khoản gửi phiên bản cùng ba trường `unit_id`, `position`, `form_of_address`. Trả hồ sơ mới |
| GET /me/session-key | Sau đồng ý, Bearer và cookie cùng phiên. Trả `login_session_id` và `key` Base64, cấm lưu cache |
| POST /admin/users/search | ADMIN đã đồng ý. Lọc theo email chứa chuỗi, vai trò và trạng thái khóa. Body có cursor UUID và limit từ 1 đến 100, mặc định 20 |
| POST /admin/users | ADMIN đã đồng ý. Cấp USER hoặc LEGAL_OFFICER với email, mật khẩu ban đầu, đơn vị và chức danh. Trả 201 |
| GET hoặc PATCH /admin/users/{id} | ADMIN đã đồng ý. Đọc chi tiết hoặc gửi phiên bản kèm một thay đổi vai trò, trạng thái khóa hoặc công tác. Không được thay đổi ADMIN |

Công tác gồm chức danh và đúng một trong `unit_id` hoặc `unit_name`. Email định danh cố định. Dữ liệu sai trả 422, thiếu quyền 403, không có đích 404, trùng hoặc phiên bản cũ 409. Không truyền email tìm kiếm, bí mật hoặc khóa đối soát qua URL. Hợp đồng lượt hỏi giữ nguyên.

### Nhật ký thao tác ở Ticket 38

Cả hai tuyến dưới `/api/v1` chỉ đọc nhật ký. Backend kiểm hạn mức, Bearer, sự đồng ý và quyền ADMIN. Phiên hết hạn, bị thu hồi hoặc tài khoản bị khóa trả 401. Thiếu quyền hoặc chưa đồng ý trả 403. Kiểm lại phiên và vai trò sau khi chờ đọc, kể cả khi không tìm thấy sự kiện hoặc cursor. Kết quả và lỗi đều có `Cache-Control: no-store`. Mã trên header `X-Request-ID` thuộc lần tra cứu. Trường `request_id` trong từng sự kiện thuộc thao tác gốc.

| Tuyến | Hợp đồng đang triển khai |
|---|---|
| POST /admin/audit/search | Body JSON, tối thiểu `{}`. Dùng POST như tìm tài khoản để giữ bộ lọc ngoài URL. Trả `items` và `next_cursor` hoặc null khi hết trang. Không tạo sự kiện mới khi tra cứu. |
| GET /admin/audit/{request_id} | Trả một sự kiện theo khóa UUID. Trả 404 nếu không có. |

- Các bộ lọc tùy chọn kết hợp bằng AND. So khớp chính xác `actor` (UUID hoặc `anonymous`), `target` (UUID, `account`, `configuration`, `build_job`, `release`), `action` (danh mục OpenAPI), `result` (`success`, `failure`) và `request_id` (UUID). `since` tính cả mốc đầu, `until` loại mốc cuối. Dùng ISO 8601 có T và múi giờ. Ví dụ ngày 01/12/2026 tại Việt Nam dùng `2026-12-01T00:00:00+07:00` đến `2026-12-02T00:00:00+07:00`.
- Cursor (PROPOSED) dùng UUID của dòng cuối đã trả. Giữ nguyên bộ lọc khi đi tiếp, bỏ cursor khi đổi bộ lọc. Sắp giảm theo `(occurred_at, request_id)`. `limit` là số nguyên từ 1 đến 100, mặc định 20. Trường thừa, khoảng rỗng hoặc đảo, mã sai định dạng và mốc không còn tồn tại trả 422. Hạn mức trả 429 kèm Retry-After.
- Chỉ trả `request_id`, `occurred_at`, `actor`, `action`, `target`, `result`. Trường text cũ ngoài danh mục được trả dưới dạng null. Không trả tên, email, nội dung lỗi gốc hay dữ liệu riêng. Khi đăng nhập sai, người thực hiện là `anonymous`. Mã tài khoản khớp, nếu có, chỉ nằm ở `target`.
- Ghi thành công cùng giao dịch, ghi thất bại trong giao dịch riêng theo cơ chế 01 và 29 (PROPOSED). Nếu không ghi được lỗi DB, API báo lỗi thay vì xác nhận thành công. Không có API sửa hoặc xóa audit. Quyền LEGAL_OFFICER xem audit văn bản vẫn PROPOSED và chưa cấp.

### Tiếp nhận snapshot thử ở Ticket 06

Hai tuyến của Backend dưới `/api/v1` dùng phiên Web đã đồng ý điều khoản và quyền LEGAL_OFFICER hoặc ADMIN. Builder không mở HTTP. Cách đọc tệp thử chỉ nằm trong [adapter kiểm thử](../tests/fixtures/intake.py). B-01 vẫn TBD.

- `POST /releases/jobs` chỉ nhận `{"snapshot_id":"<UUID>"}` đã đăng ký trong registry. Hệ thống chụp SHA-256 của manifest, phiên bản kiểm tra và đích staging. Đích đầu tiên là `neo4j-blue` khi chưa có active. Trả 202 kèm job, 404 nếu không có snapshot sẵn sàng hoặc 409 nếu staging đang bận. Khi bật điều khiển đích ở Ticket 10, trả thêm 409 nếu định danh database của đích khác registry và 503 nếu script không bật được đích. Audit `create_build` ghi ID job khi thành công. Nếu tạo job thất bại, audit ghi ID snapshot khi yêu cầu đã vào hàm tạo job. Yêu cầu bị từ chối trước đó, kể cả body sai schema (422), ghi `build_job`.
- `GET /releases/jobs/{job_id}` trả cùng cấu trúc, 404 khi không tìm thấy. Cả hai tuyến trả `job_id`, `state`, `progress` và `report`. Trong `Draft`, tiến độ đi từ `queued` sang `checking`, báo cáo còn null. Kết thúc tiếp nhận, `progress=finished` và trạng thái là `Validated` hoặc `Failed`.

**Ghi thử ở Ticket 07.** Cùng job có thêm trường `staging`, ban đầu là null. Server chụp cấu hình embedding khi tạo job. Worker nhận job đã kiểm, đọc lại snapshot và trả tiến độ qua registry. `Planned` đi với `embedding`, `Writing` đi với `writing`. Sau khi ghi, `Readback` hoặc `Failed` đi với `finished`. Lỗi dựng bổ sung vào `report.errors`, giữ kết quả tiếp nhận trong `accepted`. Báo cáo `staging` có thể mới chứa kế hoạch nếu lỗi giữa chừng. Nó ghi ID release, hash snapshot, manifest, plan và schema, cấu hình embedding, lượng nhúng mới và tái dùng, số node và quan hệ dự kiến, trạng thái index sau ghi. Xem [phạm vi và bằng chứng](../.scratch/ctu-ai-assistant-mvp/evidence/07/README.md). `Readback` chưa xác nhận đủ điều kiện phát hành.

Số thứ tự bản ghi và tham chiếu bắt đầu từ 1 trong nguồn bất biến. `accepted` chỉ gồm vị trí được phép tiếp nhận và rỗng khi có lỗi tiếp nhận. `excluded` cho biết vị trí và lý do loại theo quyền, chỉ kèm số hiệu và trích yếu khi được công bố. `omitted_references` chỉ vị trí tham chiếu phải bỏ vì đích bị loại, không trả mã đích. `errors` định vị theo bản ghi, trường và mã lỗi. Lỗi toàn manifest có `record=null`. Không trả nguyên văn hay đường dẫn.

### Xác minh và duyệt nội dung ở Ticket 09

Hai vai trò LEGAL_OFFICER và ADMIN dùng phiên Web đã đồng ý điều khoản. Backend đọc registry PostgreSQL. Chỉ Builder ghi staging. Backend không kết nối Neo4j. Ở Ticket 10, script vận hành chạy cạnh Backend để bật, tắt đích đã đăng ký và đọc lại hash trước khi chuyển. Cách bật tắt vẫn PROPOSED.

- `GET /api/v1/releases/jobs/{job_id}` trả kết quả theo job. `staging.release_id` là UUID dùng khi duyệt. Sau `Readback`, bước xác minh đưa job tới `Verified` hoặc `Failed`. Xem lỗi ở `report.errors`, chỉ mục thực tế ở `staging.indexes`, số node và cạnh đọc lại ở `staging.verification`. Lỗi sớm có thể xảy ra trước khi có đủ kết quả.
- `staging.relations.questions` giữ số dòng của Ticket 08. `staging.verification.questions` ghi kết quả từng câu theo KNOWLEDGE_GRAPH §9. `passed` khi khớp mẫu, `failed` khi sai, `unchecked` khi thiếu dữ liệu (`missing_data`) hoặc mẫu truy vấn (`missing_query`). Không cộng ca chưa kiểm vào số đạt.
- `staging.diff.base_release_id` là mốc active lúc so sánh, null ở lần dựng đầu. `new_documents`, `new_versions`, `new_effects` và `lost_relationships` là các danh sách ID. Thiếu manifest của mốc đã chọn làm bước xác minh thất bại. `staging.organizations` chứa `org_id` và `name` cho bản chiếu thử.
- `POST /api/v1/releases/{release_id}/approve` không cần body. Trả 200 cùng job `Approved`, bổ sung `staging.approved_by` và `staging.approved_at`. Trả 403 cho USER, 404 nếu không tìm thấy release, 409 nếu sai trạng thái, đã duyệt hoặc đích đã được cấp cho job khác. Audit `approve_release` dùng UUID release khi vào hàm duyệt, dùng nhãn `release` khi yêu cầu bị từ chối trước đó. Duyệt và ghi audit thành công trong cùng giao dịch. Kích hoạt thuộc Ticket 10.

### Chuyển Graph Release ở Ticket 10

Dùng phiên Web ADMIN đã đồng ý điều khoản. Các lệnh không cần body. Đích và cấu hình do registry chọn. Client chỉ gửi UUID release.

- `POST /api/v1/releases/{release_id}/activate` chuyển `Approved → Active`. Có thể cùng người duyệt. Audit dùng `activate_release`.
- `POST /api/v1/releases/{release_id}/rollback` chuyển `Retired → Active` nếu đích cũ vẫn thuộc job đó và khớp descriptor. Audit dùng `rollback_release`.
- Trả 200 với job hiện hành. Giữ `approved_by`, `approved_at` và thêm từng sự kiện vào `staging.history` với `action` (`activate`, `retire`, `rollback`), `actor` và `at`. Bản vừa thay chuyển sang `Retired`. Xem lại qua GET job. Các dấu và bản chiếu tổ chức theo cùng giao dịch với con trỏ và audit thành công.
- Trả 403 khi thiếu quyền, 404 nếu không thấy release, 409 khi đích bận, sai trạng thái, khác descriptor hoặc đã cấp lại, 503 khi không kiểm được đích. Release thử của Ticket 09 chưa có `staging.graph_hash` nhận 409, cần dựng và xác minh lại. Khi mất bản cũ, tạo job mới từ snapshot còn lưu, dựng, xác minh, duyệt rồi kích hoạt bằng ID mới.
- `run.started.release_id`, GET run và tin nhắn dùng ID chụp tại thời điểm nhận câu hỏi, kể cả khi xếp hàng. Chưa có active thì trường này là null. Cấu hình kết nối và tên đích không đi qua SSE.
- Sau rollback, GET tin nhắn trả `needs_review=true` cho câu trả lời thuộc release bị rút. Cờ tính theo `release_id` khi đọc, không sửa nội dung mã hóa hay kết quả đã gửi. Tin nhắn người dùng vẫn trả false.

## 4. Hợp đồng streaming

### 4.1. Lựa chọn giao thức

Đề xuất dùng **Server-Sent Events (SSE)** cho kết quả hỏi đáp:

- Luồng chủ yếu một chiều (server → client); thao tác ngược (hủy, trả lời hỏi lại) dùng REST.
- Chạy trên HTTP thông thường, dễ đi qua reverse proxy; có cơ chế `Last-Event-ID` để nối lại ([WHATWG HTML – Server-sent events](https://html.spec.whatwg.org/multipage/server-sent-events.html)).
- FastAPI trả SSE bằng `StreamingResponse` hoặc thư viện SSE.

`EventSource` của trình duyệt không gửi header `Authorization`. Web và Mobile dùng chung codebase nên đều đọc SSE bằng `fetch` streaming.

### Lịch sử hội thoại (Ticket 22)

Các tuyến sau lấy chủ sở hữu từ phiên đã đồng ý xử lý dữ liệu, kể cả khi người dùng là ADMIN. Định danh hợp lệ của người khác cho kết quả 404. Phản hồi có `Cache-Control: no-store`.

- `GET /conversations` trả mảng hội thoại mới cập nhật trước. `POST /conversations/search` nhận `{"query":"nghỉ phép"}` để giữ từ khóa ngoài URL. Tìm chuỗi con trong tiêu đề, gộp khoảng trắng và bỏ phân biệt hoa thường. Nếu chưa đổi tên, API dùng 64 ký tự đầu của câu hỏi đầu tiên sau khi gộp khoảng trắng, hoặc “Hội thoại trống” khi tìm hội thoại chưa có câu hỏi.
- `PATCH /conversations/{conversation_id}` nhận `{"title":"Tên mới"}` dài 1–120 ký tự sau khi bỏ khoảng trắng hai đầu. Trả hội thoại đã cập nhật. Migration 013 bổ sung cột tiêu đề mã hóa. Tin nhắn và trích dẫn giữ nguyên.
- `GET /conversations/{conversation_id}/messages` trả trang mới nhất theo thứ tự thời gian tăng dần trong trang. Ghép trang cũ vào **đầu** danh sách để đọc đủ cặp hỏi đáp theo `run_id`. Mỗi tin có `created_at`. Khi có descriptor, `release_activated_at` là mốc kích hoạt đầu tiên của Graph Release đã dùng, tách biệt với ngày xét `as_of`. Trợ lý có `release_changed=true` khi cả hai mã release đều có và khác nhau, kể cả sau rollback.
- Ba tuyến danh sách, tìm và đọc tin nhận `limit` và `cursor` trong query của GET hoặc JSON của POST. Mỗi trang tối đa 100 hội thoại hoặc 200 tin. Khi còn trang, chuyển nguyên giá trị header `X-Next-Cursor` vào `cursor` của yêu cầu tiếp theo, giữ nguyên bộ lọc. Tải lại từ đầu để thấy các thay đổi mới.
- `GET /me/conversations/export` trả tệp JSON gồm mảng hội thoại, mỗi mục thêm `messages` theo thứ tự thời gian. Thêm `?conversation_id=<UUID>` để chỉ lấy một hội thoại. Truy vấn tiêu đề và tin nhắn dùng chung một snapshot PostgreSQL, không giới hạn theo kích thước trang. Chỉ dùng lịch sử đã lưu và metadata release, không chạy lại model hay đọc checkpoint, SSE hoặc Long-term Memory.

### Bộ nhớ dài hạn (Ticket 24)

- `GET /me/memories` trả mảng mục của chủ phiên đã đồng ý xử lý dữ liệu. Mỗi mục có `id`, `key` (`role`, `unit`, `presentation` hoặc `topic`), `value`, `conversation_id`, `message_id` và `updated_at`. Mỗi khóa có tối đa một mục. Khi cập nhật, mục nhận ID mới để thao tác xóa từ danh sách cũ không xóa nhầm phiên bản mới.
- `DELETE /me/memories/{id}` xóa một mục, trả 404 nếu ID không còn hoặc thuộc chủ khác. `DELETE /me/memories` xóa tất cả mục của chủ phiên tới mốc xóa. Cả hai giữ lịch sử hội thoại, trả 204 sau khi ghi bền vững dấu xóa và hoàn tất giao dịch. Lỗi ghi nhật ký trả 503.
- Trích xuất chạy nền sau khi lưu kết quả lượt hỏi. Danh sách có thể chưa có mục mới ngay khi nhận `run.completed`. Khi mở hội thoại hoặc tiếp tục lượt đang chờ, hệ thống đọc lại các mục hiện còn.

### 4.2. Vòng đời một lượt hỏi

**Đối soát hai giao dịch (CONFIRMED, Ticket 04).** Client tạo khóa riêng trước mỗi POST. Dùng header `Idempotency-Key` cho cả POST và GET đối soát. Thiếu khóa trả 422. Không đưa khóa vào URL, log hay `history.state`. Server xác thực và kiểm chủ từ phiên.

- `POST /conversations` với `{}` trả 201 và hội thoại. Hội thoại có thể chưa có câu hỏi.
- `POST /conversations/{conversation_id}/messages` với `{"question":"…"}` trả 202 và `{"run_id":"…"}`. Trả 503 khi con trỏ có active nhưng không còn đích hợp lệ cho release đó (Ticket 10).
- Trong cùng tài khoản, thao tác và đích (hội thoại khi gửi), cùng khóa và payload trả lại kết quả đã ghi. Khác payload hợp lệ hoặc dùng khóa tạo để gửi trả 409. Ghi nhận khóa và dữ liệu trong cùng giao dịch.
- `GET /api/v1/requests/reconcile` chỉ đọc, không có body. Ngoài khóa, gửi header `X-Operation: create_conversation` hoặc `X-Operation: send_message`. Chỉ thao tác gửi yêu cầu thêm `X-Conversation-ID` là UUID của hội thoại đã biết. Tổ hợp header sai trả 422.
- HTTP 200 với `{"status":"recorded","conversation_id":"…"}` khi đã tạo, thêm `"run_id":"…"` khi đã nhận câu hỏi. Kết quả này xác nhận giao dịch, không khẳng định run đã hoàn thành.
- HTTP 200 với `{"status":"unknown"}` nếu chưa thấy bản ghi đúng chủ và phạm vi, kể cả khi giao dịch chưa commit hoặc thuộc tài khoản khác. Không suy ra giao dịch thất bại. Khi chưa rõ hoặc GET lỗi, hiển thị **chưa xác nhận**, cho thử đọc lại. Không đoán ID, không tự POST lại. Sau khi tìm lại 201 bị mất, mở hội thoại và báo nếu chưa gửi câu hỏi.
- Chỉ lưu bản băm khóa trong PostgreSQL theo vòng đời hội thoại (tạo) hoặc lượt hỏi (gửi). Xóa cùng dữ liệu tương ứng. Không dùng thời hạn SSE hay thời hạn phiên để hết hiệu lực chống trùng.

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
    B-->>C: SSE tiến trình + lưu tạm sự kiện
    alt Mất kết nối
        C->>B: GET /runs/{run_id}/events (Last-Event-ID)
        B-->>C: Phát lại sự kiện sau ID đó
    end
    A-->>B: Kết quả đã kiểm chứng
    B->>B: Commit câu trả lời, trạng thái và trích dẫn nếu có
    B-->>C: answer.delta, citations nếu có, run.completed
```

Run tiếp tục ở phía server khi client mất kết nối. Lưu sự kiện SSE (CONFIRMED, spec MVP):

- Backend chỉ lưu tạm sự kiện của run để client kết nối lại bằng `Last-Event-ID` trong vòng đời run và một khoảng ngắn sau sự kiện cuối. Không lưu dài hạn ([MEMORY §10](MEMORY.md#10-thời-hạn-lưu-trữ-và-dọn-dữ-liệu)).
- Mất kết nối không làm chạy lại run.
- Run đã hoàn thành: client lấy kết quả từ tin nhắn, trích dẫn và trạng thái đã lưu, không qua phát lại sự kiện.
- Chỉ một worker API sở hữu tác vụ và bộ đệm. Xem cấu hình [README](../README.md#kiểm-thử-ticket-02-và-04).

**Điều phối đã duyệt cho 04.** API giữ 202 với run đã tiếp nhận. Mặc định một lượt chạy, bốn lượt chờ tối đa 30 giây, cấu hình được, không là SLA. Đầy hoặc quá hạn kết thúc bằng `UNAVAILABLE` với thông báo bận đã lưu, không gọi model. Giữ riêng 429 cho rate limit. Bộ đệm trong RAM giữ suốt lượt và mặc định 30 giây sau khi kết thúc. Thiếu bộ đệm trả 410 để đọc trạng thái và lịch sử. Khởi động lại chuyển lượt dở mất tác vụ thành `interrupted`. Hủy thành công ghi `cancelled`. Cả hai là trạng thái thực thi, không phải quyết định pháp lý.

`GET /api/v1/runs/{run_id}` và `POST /api/v1/runs/{run_id}/cancel` (không body) trả 200 `RunInfo` của chủ hoặc 404. Trường `execution` nhận `running`, `waiting_clarification`, `completed`, `cancelled`, `expired`, `interrupted` hoặc `failed`. `queued` cho biết lượt đang chờ suất xử lý. Hàng đầy và hết hạn xếp hàng có `abstain_reason` lần lượt là `queue_full` và `queue_timeout`. Hủy cả run lặp hoặc sau hoàn tất trả kết quả hiện có. Đóng SSE không hủy tác vụ.

**Hỏi làm rõ (Ticket 19).** Khi cần người dùng bổ sung, API lưu câu hỏi và phát `clarify`, có thể kèm `citations`, rồi kết thúc đợt SSE bằng `run.completed` với `status=CLARIFY`. Run chuyển sang `waiting_clarification`, giữ release và nhả suất xử lý. Khi tải lại, client lấy `clarification_id` và `clarify_expires_at` của câu còn hiệu lực trong lịch sử.

- `POST /api/v1/runs/{run_id}/clarification` nhận đúng hai trường chuỗi `clarification_id` và `answer`. HTTP 202 trả `run_id` cùng `last_event_id` để nối đợt mới bằng `Last-Event-ID`. ID cũ ngoài bộ đệm trả 410. Client đọc lại lịch sử.
- Nút dừng lượt chờ gửi `POST /api/v1/runs/{run_id}/cancel?clarification_id=…`. API chỉ hủy đúng vòng còn hạn. Trả lời hoặc dừng nhầm vòng trả 409. Hủy và hết hạn giữ lịch sử.
- Gửi câu mới khi đang chờ bổ sung trả 409. Nếu câu đã được nhận vào hàng trước khi lượt trước dừng để hỏi, API giữ biên nhận và kết thúc câu xếp hàng bằng `UNAVAILABLE` với `clarification_pending` để bảo vệ checkpoint.

### 4.3. Các loại sự kiện

Bảng mô tả cả luồng đích. Ticket 11 bổ sung hai giai đoạn `retrieving` và `checking_validity`, sự kiện `citations` sau `answer.delta` đã kiểm chứng, cùng `claims` và `citations` mã hóa trong `Message` của `GET /conversations/{id}/messages`. Mở chi tiết tệp nguồn thuộc Ticket 32. Xem schema `StreamEvent` trong OpenAPI do API sinh.

| Sự kiện | Khi nào | Dữ liệu chính |
|---|---|---|
| `run.started` | Bắt đầu | `run_id`, `release_id` |
| `progress` | Chuyển giai đoạn | `stage` gồm `queued`, `understanding`, `retrieving`, `checking_validity`, `generating`, `verifying`. Không chứa nội dung pháp lý |
| `clarify` | Cần dữ kiện | Câu hỏi, các lựa chọn gợi ý nếu có, dữ kiện còn thiếu |
| `answer.delta` | Có nội dung **đã đạt kiểm chứng** | Đoạn văn bản, `segment_id`, `claim_ids` liên quan |
| `citations` | Gắn trích dẫn cho đoạn đã kiểm chứng | `as_of` của lượt và danh sách `citations` (xem §5). Web dùng ngày từ server khi hiển thị trực tiếp và khi đọc lại |
| `run.completed` | Kết thúc | `status`: ANSWERED, PARTIAL, CLARIFY, ABSTAINED, UNAVAILABLE; `abstain_reason`; hướng dẫn liên hệ nếu có |
| `run.cancelled` | Đã ghi nhận hủy | Không có quyết định pháp lý |
| `error` | Lỗi không phục hồi | Problem Details |
| `heartbeat` | Định kỳ | Giữ kết nối qua proxy |

Mỗi sự kiện nghiệp vụ có `id` tăng liên tiếp từ 1 trong run. `heartbeat` không có ID, không lưu. Chỉ gửi sự kiện sau `Last-Event-ID`. Mốc hợp lệ gồm 1–9 chữ số ASCII theo Ticket 02. Thiếu mốc hoặc sai định dạng thì đọc từ đầu nếu còn đệm. Mốc vượt cuối đệm trả 410. Client phát hiện mất đoạn thì đọc lại bản lưu, báo nếu chưa có kết quả.

```text
id: 7
event: answer.delta
data: {"event":"answer.delta","segment_id":"s1","claim_ids":[],"text":"Xin chào!"}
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

Định danh và cấu trúc `unit_path` phụ thuộc dataset (TBD). Trích dẫn do hệ thống tạo từ evidence đã kiểm, không lấy từ văn bản LLM sinh. Ở Ticket 11, `Message` lưu thêm `claims` (`claim_id`, `kind` là `quote` hoặc `summary`, `text`, `evidence_refs`) và `citations` (bổ sung `unit_id`, `version.version_id` và `source.{fragment_id, page, offset, length, sha256}` cạnh `document`, `unit_path`, `quote`, `source_ref`); `blocks` và `assumptions` chờ các ticket P3.

## 6. Giao tiếp nội bộ

### 6.1. Module backend ↔ module AI (interface Python)

| Thao tác | Mô tả |
|---|---|
| `explicit_as_of` | AI đọc mốc ngày rõ trong câu hỏi trước khi Backend ghi lượt. Dùng ngày hỏi theo múi giờ hệ thống khi thiếu mốc. Mốc sau “tại ngày” được ưu tiên. Không suy luận chuyển tiếp ở Ticket 11. |
| `start_run` | Xử lý lượt Backend đã ghi nhận, nhận câu hỏi, `conversation_id`/`thread_id`, `user_context`, `as_of` và trả tiến trình cùng kết quả đã kiểm để Backend lưu và phát SSE |
| `resume_run` | Tiếp tục sau `clarify` |
| `cancel_run` | `cancel_run(run_id)` chuyển tín hiệu hủy đến tác vụ AI cùng tiến trình. Backend đã kiểm chủ và ghi nhận hủy có điều kiện. Nếu lượt còn chờ, bỏ khỏi hàng đợi mà không gọi model. |
| `delete_thread` | Xóa checkpoint khi người dùng xóa hội thoại |
| `health` | Trạng thái model server, Neo4j, embedding |

`user_context` do module backend tạo từ phiên đăng nhập và truyền trong tiến trình; không nhận từ client ([SECURITY.md §4](SECURITY.md#4-ngữ-cảnh-người-dùng-gửi-sang-ai-service)).

### 6.2. Module backend ↔ Builder worker

Builder không có HTTP API. Module backend ghi job vào bảng job PostgreSQL; Builder lấy job (`SELECT … FOR UPDATE SKIP LOCKED`), cập nhật trạng thái, báo cáo kiểm tra và diff vào registry. Kích hoạt và rollback release là thao tác của module backend trên registry (chỉ ADMIN, kích hoạt từ `Approved`, rollback từ `Retired`), không cần Builder. Chi tiết vòng đời ở [KG_BUILDER.md](KG_BUILDER.md).

## 7. TBD

- Endpoint tiếp nhận và quản lý văn bản (phụ thuộc dataset, B-06).
