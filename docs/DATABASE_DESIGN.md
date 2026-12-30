# Thiết kế cơ sở dữ liệu sơ bộ

Trạng thái: **DRAFT** · Nhãn trạng thái theo [README](../README.md#quy-ước-trạng-thái-quyết-định).

> Tài liệu chỉ mô tả **mô hình dữ liệu khái niệm**. Chưa chốt schema vật lý, kiểu cột, index, migration hoặc bất kỳ cấu trúc nào phụ thuộc dataset. Mô hình đồ thị pháp lý nằm ở [KNOWLEDGE_GRAPH.md](KNOWLEDGE_GRAPH.md).

## 1. Định hướng lưu trữ

PROPOSED: kết hợp ba kho, mỗi kho một trách nhiệm.

| Kho | Trách nhiệm | Không chứa |
|---|---|---|
| PostgreSQL | Dữ liệu nghiệp vụ, hội thoại, memory, checkpoint, audit, job, registry văn bản, release descriptor | Nội dung pháp lý dùng để trả lời (trừ khi quyết định ở §6 thay đổi) |
| Neo4j | Graph Release: cấu trúc, phiên bản, hiệu lực, quan hệ pháp lý, tổ chức, đối tượng, quy trình, vector, full-text | Dữ liệu cá nhân, hội thoại, memory |
| File Storage | Tệp gốc văn bản, snapshot dữ liệu đã chuẩn bị, báo cáo xác minh, bản sao lưu | Dữ liệu cần truy vấn quan hệ |

## 2. Nguồn chuẩn của từng loại dữ liệu

Nguyên tắc P7 trong [ARCHITECTURE.md](ARCHITECTURE.md#1-nguyên-tắc-kiến-trúc): mỗi loại dữ liệu có một nguồn chuẩn duy nhất; dữ liệu ở nơi khác là bản chiếu một chiều.

```mermaid
flowchart LR
    subgraph PG["PostgreSQL (nguồn chuẩn nghiệp vụ)"]
        U["Người dùng, vai trò, đơn vị"]
        C["Hội thoại, tin nhắn, trích dẫn"]
        R["Registry văn bản, trạng thái xác minh"]
        GR["Release descriptor"]
    end
    subgraph SNAP["Snapshot dữ liệu đã chuẩn bị (bất biến)"]
        L["Nội dung pháp lý có cấu trúc"]
    end
    FS["File Storage: tệp gốc"]
    NEO["Neo4j release (chỉ đọc khi phục vụ)"]
    L --> NEO
    R -. "metadata quản lý" .-> NEO
    NEO -. "bản chiếu cây đơn vị" .-> U
    FS -. "hash, định vị nguồn" .-> NEO
```

Rủi ro không đồng nhất và cách giảm:

| Rủi ro | Giảm thiểu đề xuất |
|---|---|
| Metadata văn bản bị sửa ở PostgreSQL nhưng release đang phục vụ còn giá trị cũ | Release lưu `snapshot_hash`; giao diện hiển thị "đã sửa, chưa phát hành"; câu trả lời luôn ghi `release_id` |
| Cây đơn vị trong quản trị khác cây đơn vị trong đồ thị | Nguồn chuẩn là dataset và văn bản đã xác minh, quản lý trong đồ thị; PostgreSQL nhận bản chiếu khi kích hoạt release và chỉ tự sửa thông tin vận hành (CONFIRMED, B-08) |
| Tệp gốc bị thay mà hash trong đồ thị không đổi | Tệp gốc bất biến theo nội dung (content-addressed); thay tệp tạo bản ghi mới |
| Hội thoại cũ trích dẫn văn bản đã bị thay thế | Trích dẫn lưu `release_id`, định danh phiên bản và nguyên văn tại thời điểm trả lời |

## 3. Định danh ổn định

PROPOSED, chi tiết cách sinh phụ thuộc dataset (TBD).

| Đối tượng | Định danh | Ghi chú |
|---|---|---|
| Văn bản (Work) | `doc_id` ổn định, không phụ thuộc vị trí lưu trữ | Ứng viên: chuẩn hóa từ loại văn bản, cơ quan ban hành, số ký hiệu, năm. Số ký hiệu không đủ duy nhất khi khác cơ quan. |
| Phiên bản văn bản (Expression) | `doc_id@YYYY-MM-DD` theo ngày bắt đầu hiệu lực của phiên bản | Theo cách đặt tên Expression của Akoma Ntoso |
| Đơn vị pháp luật | `doc_id/<đường dẫn cấu trúc>` ví dụ `.../chuong-2/dieu-5/khoan-2/diem-a` | Ổn định qua các phiên bản nếu đơn vị không bị đánh số lại; trường hợp đánh số lại cần quy tắc riêng (TBD) |
| Phiên bản đơn vị | `unit_id@YYYY-MM-DD` | |
| Tệp nguồn | SHA-256 của nội dung | Content-addressed |
| Đơn vị tổ chức | `org_id` thống nhất giữa dataset, đồ thị và PostgreSQL (lấy theo dataset; đơn vị chưa có căn cứ do quản trị tạo được đánh dấu riêng) | Lịch sử thành lập, đổi tên, giải thể, chia tách, sáp nhập quản lý trong đồ thị (B-08) |
| Graph Release | `release_id` | Gắn snapshot hash, schema fingerprint, embedding model |

Nhận định: cách đặt định danh theo mô hình FRBR của Akoma Ntoso và ELI (Work, Expression, Manifestation) cho phép tham chiếu ổn định tới văn bản nói chung và tới nội dung tại một thời điểm ([Akoma Ntoso Naming Convention](https://docs.oasis-open.org/legaldocml/akn-nc/v1.0/csprd02/akn-nc-v1.0-csprd02.html), [ELI Implementation Guide](https://op.europa.eu/documents/2050822/2138819/ELI+-+A+Technical+Implementation+Guide.pdf/)).

## 4. Phân biệt các loại thời gian

CONFIRMED yêu cầu phân biệt; cách lưu là PROPOSED.

| Khái niệm | Trường | Nơi lưu | Ý nghĩa |
|---|---|---|---|
| Ngày ban hành | `issued_date` | Văn bản | Ngày ký |
| Thời gian hiệu lực (valid time) | `effective_from`, `effective_to` | Văn bản, phiên bản đơn vị, tác động pháp lý, biểu mẫu, quy trình, chức năng | Khoảng thời gian pháp lý có hiệu lực |
| Thời điểm xảy ra sự việc | `event_date` | Trạng thái hội thoại | Do người dùng cung cấp hoặc suy ra |
| Ngày áp dụng khi trả lời | `as_of` | Trạng thái lượt hỏi, câu trả lời | Mốc dùng để chọn phiên bản |
| Thời điểm hệ thống ghi nhận (transaction time) | `recorded_at`, `superseded_at` | Registry văn bản, snapshot, release | Hệ thống biết thông tin này từ khi nào |
| Thời điểm phát hành | `activated_at`, `retired_at` | Release (lịch sử kích hoạt, rollback) | Release được dùng để trả lời trong khoảng nào |

**Quyết định (CONFIRMED 11/12/2026, E-07):**

- Thời gian hiệu lực quản lý ở cấp văn bản và điều khoản trong đồ thị.
- Thời gian hệ thống sử dụng tri thức quản lý ở **cấp Graph Release**: lịch sử kích hoạt, rollback, khôi phục release cũ. Không làm bi-temporal đầy đủ trên từng node và relationship.
- Mỗi lượt hỏi đáp **cố định `release_id`** khi bắt đầu và lưu các căn cứ đã sử dụng, nhờ đó trả lời được "ngày 01/03 hệ thống dựa trên dữ liệu nào" khi điều tra phản hồi sai.
- Lưu trữ snapshot và release (CONFIRMED 12/12/2026, E-07): mọi release descriptor giữ trong PostgreSQL. Vùng đang chạy mặc định chỉ giữ snapshot của hai release gần nhất (số này cấu hình được). Snapshot cũ hơn được nén, mã hóa và lưu riêng, không nằm trong vòng 7 bản `pg_dump` hằng ngày. Bản lưu này giữ khi còn hội thoại tham chiếu `release_id`. Chỉ xóa snapshot khỏi vùng đang chạy sau khi script đã kiểm tra bản lưu mở được. Job dọn xóa bản lưu khi không còn hội thoại tham chiếu và release không nằm trong hai bản nóng. Cùng script backup/restore của J-03, không có màn hình quản lý. Chi tiết lệnh để khi triển khai.

## 5. Mô hình khái niệm dữ liệu nghiệp vụ (PostgreSQL)

```mermaid
erDiagram
    USER ||--o{ USER_ROLE : has
    ROLE ||--o{ USER_ROLE : grants
    ORGANIZATION ||--o{ ORGANIZATION : parent_of
    USER }o--o{ ORGANIZATION : member_of
    USER ||--o{ CONVERSATION : owns
    CONVERSATION ||--o{ MESSAGE : contains
    MESSAGE ||--o{ MESSAGE_CITATION : cites
    MESSAGE ||--o{ FEEDBACK : receives
    FEEDBACK ||--o| FEEDBACK_REVIEW : reviewed_by
    LEGAL_DOCUMENT_RECORD ||--o{ DOCUMENT_FILE : has
    LEGAL_DOCUMENT_RECORD ||--o{ DOCUMENT_REVIEW : reviewed_in
    DATA_SNAPSHOT ||--o{ GRAPH_RELEASE : built_into
    GRAPH_RELEASE ||--o{ RELEASE_VERIFICATION : verified_by
    JOB }o--o| GRAPH_RELEASE : produces
    MODEL_PROFILE ||--o{ MODEL_ASSIGNMENT : used_by
    USER ||--o{ AUDIT_LOG : acts
```

Nhóm thực thể và ghi chú:

| Nhóm | Thực thể | Ghi chú |
|---|---|---|
| Danh tính | `USER`, `ROLE`, `USER_ROLE`, `SESSION/REFRESH_TOKEN` | Tài khoản riêng của hệ thống (C-03); mật khẩu băm Argon2id. SSO thuộc giai đoạn triển khai tại trường ([SCOPE §5](SCOPE.md#5-giai-đoạn-dự-án-và-triển-khai)) |
| Tổ chức | `ORGANIZATION`, `MEMBERSHIP` (người dùng thuộc đơn vị, chức vụ, thời gian), `ORGANIZATION_CONTACT` | Cây đơn vị có lịch sử; cần cho câu hỏi theo đơn vị và gợi ý ngữ cảnh người dùng. Thông tin liên hệ dùng cho hướng dẫn liên hệ đơn vị có thẩm quyền; nguồn: dataset (CONFIRMED, C-11) |
| Hội thoại | `CONVERSATION`, `MESSAGE`, `MESSAGE_CITATION` | Tin nhắn trợ lý lưu `status` (ANSWERED, PARTIAL, CLARIFY, ABSTAINED, UNAVAILABLE), `as_of`, `release_id`, câu hỏi đã diễn giải, model profile đã dùng |
| Phản hồi | `FEEDBACK`, `FEEDBACK_REVIEW` | Phân loại lỗi, trạng thái xử lý, người xử lý |
| Bộ nhớ | LangGraph `PostgresStore` (namespace theo `user_id`); không bảng `CONSENT` / `MEMORY_SETTING` riêng | Long-term Memory tự động; thời hạn và mã hóa: [MEMORY.md](MEMORY.md). Hồ sơ tài khoản có `terms_accepted_at` cho thông báo lần đầu |
| Checkpoint | Bảng do `PostgresSaver` quản lý | Không truy cập trực tiếp từ backend |
| Văn bản | `LEGAL_DOCUMENT_RECORD`, `DOCUMENT_FILE`, `DOCUMENT_REVIEW` | Registry quản lý văn bản (LEGAL_OFFICER, ADMIN): metadata khai báo, quyền sử dụng (được phổ biến cho toàn bộ người dùng, metadata được công bố; K-19), trạng thái xác minh, tệp gốc. Không có mức truy cập theo văn bản ([ADR-0002](adr/0002-khong-phan-quyen-van-ban.md)). Không phải cấu trúc điều khoản. |
| Dữ liệu và đồ thị | `DATA_SNAPSHOT`, `GRAPH_RELEASE`, `RELEASE_VERIFICATION`, `GRAPH_TARGET` | Descriptor, không chứa nội dung đồ thị |
| Tác vụ | `JOB`, `JOB_EVENT` | Builder, embedding. Sao lưu là script ngoài, áp dụng lại yêu cầu xóa từ nhật ký độc lập với bản dump trước khi phục vụ theo [DEPLOYMENT §4](DEPLOYMENT.md#4-sao-lưu-và-khôi-phục). Không có bảng quản lý sao lưu riêng |
| Cấu hình | `SYSTEM_SETTING`, `MODEL_PROFILE`, `MODEL_ASSIGNMENT` | Model profile: engine, endpoint nội bộ, model id, context window, khả năng tool calling và structured output; assignment: vai trò sử dụng (router, generator, judge, embedding, reranker) |
| Kiểm toán | `AUDIT_LOG` | Chỉ ghi thêm. Khóa chính `request_id`, thời điểm, người, hành động, đối tượng, kết quả. [005](../migrations/005_audit_reader.sql) bổ sung chỉ mục giảm dần theo thời điểm và mã yêu cầu, cấp SELECT cho sáu cột bên cạnh INSERT của 001. Không cấp UPDATE, DELETE hoặc TRUNCATE cho ctu_api. |

### Tài khoản và phiên trong migration 004

`app.sessions.login_session_id` là UUID duy nhất, bắt buộc, mặc định ngẫu nhiên riêng từng dòng kể cả khi nâng cấp từ 003. Refresh thay các băm và thời hạn trên cùng dòng. Không lưu khóa giải mã phiên. `app.users` giữ email duy nhất, thêm `locked`, `version` dương, `position`, `form_of_address` và FK `unit_id` có thể trống. Khóa quản trị độc lập hạn khóa tạm khi đăng nhập sai.

`app.account_units` giữ UUID nội bộ, tên hiển thị và tên chuẩn hóa duy nhất. Dữ liệu do ADMIN thêm trong giao dịch cấp hoặc sửa tài khoản. Chỉ liên kết danh mục chính thức sau khi có căn cứ, không dùng ID này làm mã tổ chức pháp lý. Bootstrap áp dụng lần lượt migration dưới khóa giao dịch. Chạy lại không đổi mật khẩu, cấp lại UUID phiên hay viết lại lịch sử.

### Metadata văn bản cần lưu ở registry (PROPOSED)

Để đáp ứng yêu cầu lưu thuộc tính và liên kết giữa các văn bản (FR-LO-03, FR-LO-05), registry nên lưu tối thiểu: loại văn bản, số ký hiệu, trích yếu, cơ quan hoặc đơn vị ban hành, người ký, ngày ban hành, ngày có hiệu lực, ngày hết hiệu lực, tình trạng hiệu lực do LEGAL_OFFICER xác nhận trên hệ thống, lĩnh vực, đối tượng áp dụng tóm tắt, phạm vi áp dụng (toàn trường, đơn vị), văn bản căn cứ, văn bản bị sửa đổi, thay thế, bãi bỏ, nguồn và tệp gốc. Danh sách cuối cùng phụ thuộc dataset (TBD).

## 6. Có lưu nội dung pháp lý có cấu trúc trong PostgreSQL không?

TBD. Hai phương án:

| | A. PostgreSQL chỉ giữ registry | B. PostgreSQL giữ cả cấu trúc pháp lý chuẩn |
|---|---|---|
| Nguồn chuẩn nội dung | Snapshot dataset | PostgreSQL |
| Neo4j | Bản chiếu từ snapshot | Bản chiếu từ PostgreSQL |
| LEGAL_OFFICER sửa nội dung trên giao diện | Khó; phải sửa ở pipeline dataset | Dễ; có lịch sử, có transaction |
| Khối lượng công việc | Thấp hơn | Cao hơn (mô hình quan hệ cho cấu trúc và phiên bản) |
| Phụ thuộc dataset | Cao | Trung bình |

Đề xuất tạm: bắt đầu với **A**. Chuyển sang B nếu xác định LEGAL_OFFICER cần chỉnh sửa nội dung có cấu trúc trực tiếp trên hệ thống. Câu hỏi này có ảnh hưởng lớn, được ghi tại [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md#b-dataset-và-tiếp-nhận-dữ-liệu).

## 7. Không mất lịch sử

CONFIRMED yêu cầu; cơ chế PROPOSED:

- Văn bản, phiên bản, tệp gốc, snapshot, release đều **chỉ thêm, không ghi đè**. Thay đổi tạo bản ghi mới với `recorded_at`.
- Xóa văn bản do nhập sai dùng xóa mềm có lý do và audit; không áp dụng cho văn bản hết hiệu lực (hết hiệu lực không phải xóa).
- Release cũ được giữ theo chính sách lưu snapshot ở §4 (CONFIRMED, E-07) để rollback và để tái lập câu trả lời cũ.

## 8. Truy cập và bảo mật cơ sở dữ liệu

- Mỗi tiến trình (API, Builder) một tài khoản PostgreSQL với quyền tối thiểu. Trong tiến trình API, module backend không đọc bảng checkpoint, module AI không đọc bảng tài khoản và mật khẩu; ràng buộc này giữ bằng tách schema và repository, không bằng role ([ADR-0004](adr/0004-hai-tien-trinh-ung-dung.md)).
- Neo4j Community không có phân quyền theo vai trò chi tiết, nên không tách quyền đọc/ghi bằng tài khoản trong cùng instance. Cách ly đặt ở kiến trúc: AI Service chỉ kết nối instance đang active và chạy mẫu truy vấn đã đăng ký trong giao dịch đọc; Builder chỉ kết nối instance staging (xem [SECURITY.md §5](SECURITY.md#5-bảo-mật-dịch-vụ-và-dữ-liệu), [KG_BUILDER.md §9](KG_BUILDER.md#9-quyền)).
- Connection pooling: pool của driver PostgreSQL cho Python ở module backend ([ADR-0003](adr/0003-backend-python-fastapi.md)); pool của psycopg cho LangGraph; driver Neo4j có pool sẵn. Kích thước pool là TBD theo tải.
