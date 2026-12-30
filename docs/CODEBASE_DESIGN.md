# Thiết kế codebase CTU AI Assistant · MVP P1–P6

**DRAFT · PROPOSED · 12/12/2026** · [Spec MVP](../.scratch/ctu-ai-assistant-mvp/spec.md) đang ở trạng thái `ready-for-agent`. Trạng thái đó áp dụng cho spec. Tài liệu này phục vụ `to-tickets` và Codex. [AGENTS.md](../AGENTS.md) cho phép lập trình và kiểm thử theo ticket được giao.

**Đọc trước khi tách việc.** Dùng [thuật ngữ](../GLOSSARY.md), [yêu cầu](REQUIREMENTS.md), [mức tối thiểu và quyền](FUNCTIONAL_DESIGN.md), [câu hỏi mở](OPEN_QUESTIONS.md). Khi có khác biệt, ưu tiên ADR và tài liệu chuyên đề theo spec. Mọi tên đường dẫn, interface bổ sung, cách nối module và lựa chọn thư viện dưới đây là đề xuất kỹ thuật. Chúng không đổi [nhãn quyết định](../README.md) hay tạo ADR mới.

**Đi nhanh** · [Cây thư mục](#1-cấu-trúc-repo) · [Phụ thuộc](#2-hướng-phụ-thuộc) · [API và client](#3-api-và-client) · [Hỏi đáp](#4-một-lượt-hỏi) · [AI](#5-module-ai) · [Builder](#6-builder-và-graph-release) · [Dataset](#7-phần-chờ-dataset) · [Kiểm thử](#8-ba-seam-kiểm-thử) · [Vận hành](#9-vận-hành-và-ci) · [Bàn giao](#10-bàn-giao-cho-to-tickets)

## 1. Cấu trúc repo

Một codebase Python, hai entrypoint theo [ADR-0003](adr/0003-backend-python-fastapi.md) và [ADR-0004](adr/0004-hai-tien-trinh-ung-dung.md). Một codebase React cho cả Web và Android. Ưu tiên gom theo hành vi. Ví dụ, đổi quy tắc nối lại SSE chỉ chạm module hội thoại và trình đọc sự kiện. Chia toàn repo theo `controllers / services / repositories` sẽ rải một thay đổi qua nhiều thư mục và dễ cho phép đọc chéo kho dữ liệu.

Đây là cây đích. Mỗi dòng trong các gói nghiệp vụ có thể bắt đầu bằng một tệp Python. Chỉ tách thành gói khi cần giấu nhiều chi tiết. Tạo theo lát chức năng, tránh dựng sẵn thư mục rỗng.

```text
/
├── AGENTS.md, README.md, GLOSSARY.md
├── docs/                         tài liệu thiết kế, adr/, agents/
├── .scratch/ctu-ai-assistant-mvp/ spec.md và issues/ khi tách ticket
├── pyproject.toml                một dự án Python, cấu hình kiểm tra import
├── src/ctu_assistant/
│   ├── api.py                    ghép FastAPI, backend, AI
│   ├── worker.py                 ghép và chạy Builder worker
│   ├── backend/
│   │   ├── identity.py           phiên, hồ sơ, quyền chức năng
│   │   ├── conversations.py      lịch sử, run, SSE, phản hồi
│   │   ├── documents.py          registry, rà soát, tra cứu và tệp
│   │   ├── releases.py           yêu cầu build, phê duyệt, đổi release
│   │   └── operations.py         tổ chức, cấu hình, giám sát, dọn dữ liệu
│   ├── ai/
│   │   ├── public.py             interface Python cho backend
│   │   ├── runtime.py            LangGraph, state, Budget, hủy, đo lường
│   │   ├── planning.py           hiểu câu hỏi, Router, Template Planner
│   │   ├── retrieval.py          công cụ đọc, hợp nhất, đọc lại nguồn
│   │   ├── rules.py              Legal Rules và Decision Policy
│   │   ├── answer.py             sinh, kiểm chứng, trích dẫn, trình bày
│   │   ├── memory.py             checkpoint, tóm tắt, Long-term Memory
│   │   └── offline.py            interface một lượt độc lập ở P6
│   ├── builder/
│   │   ├── intake.py             adapter tiếp nhận thật chờ nhóm B
│   │   ├── plan.py               kiểm đầu vào, ánh xạ, định danh, GraphPlan
│   │   ├── writer.py             schema, index, embedding, ghi staging
│   │   └── verify.py             readback, kiểm tra, diff, descriptor
│   ├── graph/                    khái niệm KG, mẫu đọc dùng chung
│   ├── models/                   các port, profile và adapter mô hình
│   ├── registry.py               job, descriptor, đích và con trỏ active
│   ├── files.py                  File Storage theo hash
│   └── audit.py                  ghi sự kiện kiểm toán
├── migrations/                   PostgreSQL, phân theo chủ sở hữu
├── client/
│   ├── src/
│   │   ├── app/                  điều hướng, vai trò, cấu hình kênh
│   │   ├── transport/            generated/, phiên, đọc SSE
│   │   ├── chat/                 hội thoại, phản hồi, thẻ Citation
│   │   ├── documents/            tra cứu, xem căn cứ
│   │   ├── account/              đăng nhập, hồ sơ, dữ liệu cá nhân
│   │   ├── legal/                nghiệp vụ pháp chế trên Web
│   │   └── admin/                quản trị trên Web
│   ├── android/                  dự án do Capacitor sinh
│   └── package.json              React, TypeScript, Vite, Capacitor
├── tests/
│   ├── api/                      REST và SSE
│   ├── builder/                  job, registry và staging
│   ├── rules/                    bảng quyết định
│   ├── fixtures/                 cấu trúc tổng hợp chỉ cho test
│   └── fakes/                    adapter mô hình theo kịch bản
├── deploy/                       Compose, Dockerfile, reverse proxy
├── scripts/                      vận hành đích, backup, restore
└── .github/                      workflows/ và Dependabot
```

Đặt router FastAPI, thao tác nghiệp vụ và truy vấn PostgreSQL riêng của một module cạnh nhau. Khi cần tách tệp, giữ nguyên interface tại gói đó. Kiểu dữ liệu nằm cạnh module định nghĩa ý nghĩa và bất biến của nó. Chỉ chia sẻ kiểu khi có bên dùng thứ hai. Không lập kho `common`, lớp bọc CRUD, bus sự kiện hay bộ nạp plugin chung.

## 2. Hướng phụ thuộc

Mũi tên chỉ chiều import được phép. Khi chạy, dữ liệu trả về theo chiều ngược lại. Hai entrypoint là nơi duy nhất chọn adapter cụ thể, tạo pool, nạp cấu hình và đóng tài nguyên. Module nhận phụ thuộc qua tham số. FastAPI quản lý vòng đời và phụ thuộc của request.

| Bên gọi | Được dùng | Giới hạn bắt buộc |
|---|---|---|
| `api.py` | Backend, AI runtime, adapter của tiến trình API | Không nạp worker hoặc đường ghi đồ thị |
| `worker.py` | Builder, adapter cho job và staging | Không nạp FastAPI, hội thoại hay AI runtime |
| `backend` | `ai.public`, registry, files, audit, kiểu profile | Không import AI nội bộ, Builder, graph, driver Neo4j, SDK suy luận hay LangGraph |
| `ai` | `graph` chỉ đọc, port trong `models`, kho memory riêng | Không import backend, Builder, không đọc tài khoản hoặc tự chọn đích ghi |
| `builder` | `graph`, port trong `models`, registry, files, audit | Không gọi AI hoặc backend, không kết nối Neo4j active |
| Module dùng chung | Kiểu giá trị, thư viện đúng nhiệm vụ | Không import ngược ba gói nghiệp vụ, entrypoint hay tests |

**Phân biệt interface và implementation.** `ai.public` chỉ khai báo kiểu lệnh, kết quả, sự kiện và thao tác cho backend. `api.py` truyền implementation từ AI vào các router. Backend chuyển câu hỏi và lịch sử đã kiểm quyền, AI trả kết quả, không có callback đọc bảng tài khoản. `graph` chứa thuật ngữ, mẫu truy vấn đọc có tham số và allowlist có phiên bản. Caller cấp kết nối đúng đích. DDL, ràng buộc, tạo index và Cypher ghi chỉ thuộc Builder. Chia sẻ mẫu đọc giúp kiểm tra staging bằng đúng truy vấn sẽ dùng khi phục vụ.

**Chiều gọi nội bộ.** Router dùng `identity` để lấy phiên và quyền trước khi gọi module phụ trách. `conversations` và `documents` nhận tham chiếu đích từ registry. `runtime` điều phối `memory`, `planning`, `retrieval`, `rules` và `answer`. Hai module `retrieval` và `answer` dùng chung Legal Rules. Khi cần đối chiếu lại nguồn, runtime chuyển kết quả đọc từ retrieval cho answer. Không gọi vòng về runtime. Worker điều phối `intake → plan → writer → verify`. Chỉ entrypoint quản lý vòng đời kết nối, module nghiệp vụ quản lý phạm vi giao dịch.

**Quyền ghi và nguồn chuẩn** theo [kiến trúc](ARCHITECTURE.md) và [thiết kế dữ liệu](DATABASE_DESIGN.md). Mỗi tiến trình có tài khoản PostgreSQL riêng. Trong API, tách schema và kho truy cập theo chủ sở hữu, ví dụ `app` và `ai`. Đây là kỷ luật module trong cùng tiến trình.

| Module | Interface và dữ liệu sở hữu |
|---|---|
| `registry` | Enqueue/claim job, ghi tiến độ và kết quả, đọc descriptor, giữ/nhả đích theo run, chuyển trạng thái có điều kiện. Backend điều khiển phê duyệt và con trỏ. Worker chỉ nhận job và cập nhật phần build. Tách quyền ghi tương ứng khi cấp quyền PostgreSQL. |
| `files` | Nhận luồng byte, trả tham chiếu bất biến theo SHA-256. Đọc theo tham chiếu đã kiểm quyền, báo thiếu tệp hoặc lệch hash. Filesystem trên volume Docker, PostgreSQL giữ đường dẫn và hash. Không nhận đường dẫn tùy ý từ client. |
| `audit` | Ghi thêm người thực hiện, thời điểm, hành động, đối tượng, kết quả, `request_id`. Dùng cùng giao dịch với thay đổi thành công. Ghi thất bại riêng khi giao dịch bị hủy. Không nhận nội dung hội thoại hoặc secret. |
| `models` | Kiểu profile, assignment và port dùng chung. Backend sở hữu cấu hình bền vững. AI và Builder nhận cấu hình đã chọn cho từng run hoặc job. Không lưu khóa trong descriptor hay state. |

Tạm theo phương án A ở DATABASE_DESIGN §6. Registry giữ khai báo và trạng thái xác minh. Snapshot là nguồn nội dung pháp lý có cấu trúc, Neo4j là bản dựng. Phương án lưu cấu trúc pháp lý trong PostgreSQL vẫn `TBD`. Migration nghiệp vụ có thể dùng Alembic. Để thư viện LangGraph quản lý bảng persistence của nó.

## 3. API và client

**Seam công khai** theo [API_DESIGN §§2–5](API_DESIGN.md). Client chỉ qua reverse proxy đến FastAPI. Tên endpoint là minh họa. Dùng JSON UTF-8, thời gian ISO 8601 có múi giờ, ngày pháp lý `YYYY-MM-DD`, cursor, lỗi RFC 9457 kèm `request_id`. Kiểm độ dài, schema, quyền và giới hạn theo IP/tài khoản. Vượt rate limit trả `429` cùng `Retry-After`. Phân biệt với quá tải suy luận ở §5.

| Module backend | Interface nhìn từ client | Trách nhiệm và kết quả |
|---|---|---|
| `identity` | Xác thực, `/me`, người dùng và vai trò | Tạo ADMIN đầu tiên lúc cài, ADMIN cấp USER/LEGAL_OFFICER, đổi vai trò, khóa/mở. Không tự đăng ký. Đổi mật khẩu, đăng xuất, tự sửa đơn vị/chức danh và xưng hô. Thông báo lần đầu và ghi `terms_accepted_at`. |
| `conversations` | Hội thoại, tin nhắn, run, SSE, phản hồi | Xem, tìm, đổi tên, xuất từng hoặc mọi hội thoại, xóa. Kiểm chủ sở hữu trước mỗi thao tác. Sở hữu lịch sử mã hóa, Citation, trạng thái run và khóa chống gửi trùng. Điều phối §4. |
| `documents` | Tra cứu đã phát hành, xem nguồn, registry pháp chế | Tra theo từ khóa, số hiệu, lĩnh vực, hiệu lực. Đọc điều khoản, phiên bản, quan hệ tại `as_of` qua AI. Mở SourceFile qua files khi được phép. Tách bản đã phát hành khỏi bản đang rà soát. |
| `releases` | Tạo job, xem báo cáo, xác nhận, kích hoạt, rollback | Kiểm vai trò và trạng thái trước khi gọi registry. Trả job hoặc descriptor. Đích bận hay chuyển trạng thái sai thì từ chối, giữ nguyên active. |
| `operations` | Đơn vị, profile, kiểm tra kết nối, tác vụ, giám sát, audit | Đọc bản chiếu tổ chức theo thời điểm. Quản lý tên hiển thị, liên hệ, đầu mối theo Topic. Cấu hình model, gọi kiểm tra qua interface AI. Chỉ trả số liệu vận hành, log đã che. |

**Quyền** theo [FUNCTIONAL_DESIGN §2](FUNCTIONAL_DESIGN.md) và [SECURITY](SECURITY.md). Tách quyền chức năng, quyền phê duyệt và quyền dữ liệu cá nhân. Hồ sơ chỉ gợi ý phạm vi áp dụng. Theo [ADR-0002](adr/0002-khong-phan-quyen-van-ban.md), mọi tài khoản đã đăng nhập tra được mọi văn bản đã phát hành. Không có ACL văn bản. LEGAL_OFFICER và ADMIN cùng làm nghiệp vụ pháp chế, kể cả chạy Builder và phê duyệt. Chỉ ADMIN kích hoạt và rollback. Ma trận này áp dụng cả khi bảng nhóm endpoint minh họa gộp build vào quản trị. Chế độ USER của ADMIN chỉ đổi giao diện.

**Quản lý văn bản.** Lưu phiên bản khai báo mới với `recorded_at`, kể cả metadata, tác động bổ sung, quyền sử dụng và kết quả đối chiếu. Đánh dấu “đã sửa, chưa phát hành” nếu khác release. Nhập sai thì xóa mềm có lý do và audit. Hết hiệu lực vẫn giữ lịch sử. Pháp chế xem cấu trúc, dòng thời gian, tác động vào/ra, chuyển tiếp, cạnh chưa xác minh, tệp gốc và lỗi. Xem trước staging qua báo cáo và dữ liệu đối chiếu do Builder xuất. Không cho API truy vấn staging. Upload và đường đưa thay đổi vào snapshot chờ B-06.

**Tổ chức.** Dataset và văn bản đã xác minh là nguồn cơ cấu pháp lý. ADMIN đề xuất thay đổi kèm căn cứ qua xác minh và Graph Release. Đơn vị chưa có căn cứ chỉ dùng cho tài khoản. Dùng chung `org_id`, giữ liên hệ vận hành trong PostgreSQL theo Organization. Chỉ dùng thông tin liên hệ có nguồn.

**Client dùng chung.** `app` ghép màn hình theo [FUNCTIONAL_DESIGN §5](FUNCTIONAL_DESIGN.md). Các màn hình phụ thuộc `transport`. Sinh type và client từ OpenAPI của FastAPI bằng [@hey-api/openapi-ts](https://fastapi.tiangolo.com/advanced/generate-clients/). Khai báo cả kiểu sự kiện trong tài liệu OpenAPI để tái dùng ở TypeScript. Với SSE, dùng `fetch` có header xác thực và [eventsource-parser](https://github.com/rexxars/eventsource-parser) nếu client sinh chưa xử lý đủ nối lại. Không phân tích SSE bằng cách tự cắt từng gói mạng.

- Web và Mobile dùng chung chat, dừng, làm rõ, phản hồi, lịch sử, tra cứu, chi tiết căn cứ và Cài đặt tài khoản. Render văn bản an toàn, escape HTML/Markdown. Mở hoặc tải lại thì lấy trạng thái từ server, tiếp tục theo dõi run đang xử lý. Không đẩy đồng bộ tức thời.
- Web có `legal` cho cả hai vai trò nghiệp vụ, gồm tổng quan, quản lý và kiểm tra văn bản, quan hệ, phản hồi và release. `admin` thêm tác vụ, tài khoản, tổ chức, mô hình, giám sát và audit. Mobile ẩn cả hai khu vực. APK cài trực tiếp, địa chỉ backend cấu hình được.
- Đề xuất dùng thư viện Argon2id, giới hạn đăng nhập sai và khóa tạm. Access token ngắn hạn, refresh token xoay vòng, lưu băm phía server và thu hồi được. Web giữ access token trong bộ nhớ, refresh qua cookie `HttpOnly`, `Secure`, `SameSite` và chống CSRF. Android dùng plugin kho bảo mật dựa trên Keystore. Hai adapter phiên nằm trong `transport`.

## 4. Một lượt hỏi

### Interface Python trong tiến trình API

Giữ năm thao tác [API_DESIGN §6.1](API_DESIGN.md). Kiểu lệnh chỉ mang dữ liệu cần thiết. Backend tạo `user_context` từ phiên, gồm định danh, đơn vị và chức danh. Không ký, không nhận định danh chủ sở hữu, thread hay đích Neo4j từ body. Không có Internal HTTP, SSE nội bộ hoặc hàng đợi giữa hai module.

| Thao tác | Đầu vào và kết quả quan sát được |
|---|---|
| `start_run` | Nhận câu hỏi, `request_id`, `run_id`, hội thoại/thread, ngữ cảnh đã kiểm quyền, lượt gần đây, ngày nếu có, tham chiếu release và cấu hình. Trả luồng bất đồng bộ gồm tiến trình và kết quả đã kiểm, yêu cầu làm rõ hoặc lỗi. |
| `resume_run` | Nhận đúng chủ sở hữu, run đang chờ, thread và dữ kiện trả lời. Tiếp tục checkpoint với cùng release, trả cùng loại luồng. Không nhận state do client dựng. |
| `cancel_run` | Dừng công việc và yêu cầu suy luận của run, chặn kết quả muộn. Gọi lại an toàn. |
| `delete_thread` | Xóa checkpoint của thread đã đối chiếu với hội thoại của chủ sở hữu. Lặp lại khi đã xóa vẫn an toàn. |
| `health` | Trạng thái Neo4j active, embedding, model server và hàng đợi. Kiểm tra profile theo yêu cầu ADMIN không đổi assignment đang dùng. |

Hai nhu cầu đọc chưa được liệt kê trong năm thao tác trên. Đề xuất thêm **interface theo module**, tránh đưa truy vấn hạ tầng vào backend.

- `ai.public` công bố interface tra cứu của `retrieval`. `lookup` nhận bộ lọc hoặc tham chiếu văn bản, ngày và release do server chọn, trả danh sách hoặc chi tiết có nguồn. Không tìm thấy khác với nguồn không đọc được. Không tạo lượt chat.
- `ai.public` công bố interface cá nhân của `memory`. Liệt kê và xóa một hoặc mọi mục của chính tài khoản, dọn mục hết hạn bằng tác vụ nội bộ. Backend phục vụ `/me/memories` qua interface này. Không đọc trực tiếp bảng LangGraph.

### Từ tin nhắn tới kết quả

**Ticket 04.** Hai POST tạo hội thoại và gửi câu hỏi có khóa riêng. PostgreSQL khóa theo chủ và bản băm trong giao dịch để loại trừ dùng chéo thao tác. Khóa gửi còn gắn với hội thoại. Chỉ đọc lại bằng header theo [API_DESIGN §4.2](API_DESIGN.md#42-vòng-đời-một-lượt-hỏi). Bản rõ khóa chống trùng chỉ ở RAM. [Ticket 29](adr/0006-khoi-phuc-phien-web.md) lưu bản mã tối thiểu trước mỗi POST. Sau F5, xác thực lại đúng phiên rồi mới mở bản mã và dùng GET đối soát.

**Ticket 38.** `operations` đọc sáu cột từ PostgreSQL và chỉ trả các định danh, nhãn hợp lệ. Dùng kiểm quyền ADMIN của `accounts` và kiểm lại phiên của `identity` sau truy vấn. `audit` chỉ ghi. Lệnh nghiệp vụ giữ trách nhiệm xác định hành động và đối tượng. Web dùng `transport/audit` gọi SDK sinh từ OpenAPI. Danh sách và chi tiết nằm trong RAM theo lần đăng nhập. Xem [hợp đồng tra cứu](API_DESIGN.md#nhật-ký-thao-tác-ở-ticket-38).

**Ticket 29.** Trong Backend, `identity` kiểm phiên và quyền nhận khóa. Router `accounts` dùng lại cơ chế đó cho nghiệp vụ tài khoản, kiểm ADMIN, phiên bản hồ sơ và ghi audit cùng giao dịch. `conversations` tạo `ai.public.UserContext` từ hồ sơ đã xác thực. `account_unit_id` và chức danh là gợi ý, tách khỏi `org_id` chính thức và đối tượng pháp lý. Ở client, `transport/session` quản lý token và vòng đời `SessionVault`. Chat và Documents dùng `SessionViews` riêng cho mỗi lần đăng nhập. Chỉ transport gọi SDK.

1. **Nhận.** `POST` tin nhắn kiểm phiên, chủ sở hữu và `Idempotency-Key`. Trong một giao dịch ngắn, lưu tin nhắn, tạo run và giữ đích active. Cùng tài khoản, hội thoại, khóa và nội dung trả lại cùng `run_id`. Cùng khóa khác nội dung báo xung đột. Tuần tự hóa ghi trên cùng thread để tránh hai lần cập nhật checkpoint đồng thời.
2. **Chạy.** Trả `202 {run_id}`. Một tác vụ phía API sở hữu việc tiêu thụ luồng AI, tách khỏi tuổi thọ HTTP. 04 dùng một worker ASGI. Điều phối theo thread, mặc định một lượt chạy, bốn chờ tối đa 30 giây. Hàng đầy hoặc quá hạn lưu `UNAVAILABLE` và thông báo bận, giữ 202. `GET /runs/{id}/events` chỉ theo dõi sau kiểm quyền. Mở thêm tab, đổi thiết bị hay kết nối lại không sinh thêm tác vụ.
3. **Phát.** Backend cấp `id` tăng theo run. Phát `run.started`, rồi `progress` theo giai đoạn thực tế, có thể kèm `heartbeat`. Chưa phát nội dung pháp lý. H1 đạt cho toàn bộ câu trả lời mới cho phép `answer.delta` gắn `segment_id`, `claim_ids` và `citations`. Client chỉ nối thêm. Lỗi không phục hồi dùng `error` với Problem Details. Dùng [SSE của FastAPI](https://fastapi.tiangolo.com/tutorial/server-sent-events/) và tắt buffering của proxy trên đường này.
4. **Lưu.** Đề xuất lưu kết quả đã kiểm trước khi công bố nội dung cuối. Tin nhắn trợ lý giữ trạng thái, mã lý do, câu hỏi viết lại, `as_of`, `release_id`, profile, giả định, phần trả lời và Citation gồm phiên bản, nguyên văn, định vị nguồn. Sau khi lưu mới phát `run.completed`. Lỗi lưu không báo hoàn tất thành công. Mở lịch sử dùng bản đã lưu kèm thời điểm, cảnh báo nếu release đã đổi.
5. **Nối lại.** Khi run đang chạy, giữ tạm sự kiện trong bộ nhớ tiến trình. Đăng ký theo dõi và lấy mốc phát lại cùng lúc, chỉ gửi ID lớn hơn `Last-Event-ID`, bỏ trùng theo ID. Ngắt mạng gỡ người xem. Khi đã xong, lấy kết quả từ lịch sử, không phát lại hoặc chạy lại. Xóa bộ đệm sau khoảng cấu hình được, mặc định 30 giây sau khi kết thúc. HTTP 410 yêu cầu đọc trạng thái và lịch sử. Bộ đệm không bảo đảm phát lại qua lần khởi động lại API. Khi khởi động, đối soát run dở không còn tác vụ, báo gián đoạn và nhả đích an toàn, không tự gọi lại model.
6. **Dừng.** Lệnh hủy riêng gọi `cancel_run`, lưu trạng thái thực thi, giải phóng tài nguyên. Chỉ một trong hủy và hoàn tất được ghi kết quả cuối. Không thêm mã quyết định pháp lý cho thao tác hủy. Dòng nói về ngắt kết nối ở TECH_STACK §3.2 được hiểu theo quyết định SSE đã chốt tại API_DESIGN §4.2.

**Hỏi làm rõ.** Đề xuất phân biệt kết thúc luồng SSE và kết thúc xử lý của run. Phát `clarify`, lưu câu hỏi làm rõ, kết thúc đợt phát bằng `run.completed` với `CLARIFY`. Run chờ trên checkpoint, nhả slot suy luận, giữ liên kết đích theo §6. Khi có lệnh trả lời hợp lệ, chỉ tiêu thụ yêu cầu làm rõ đó một lần, tiếp tục cùng run với ID sự kiện tăng tiếp. [LangGraph chạy lại node chứa interrupt khi resume](https://docs.langchain.com/oss/python/langgraph/interrupts). Đặt ghi tin nhắn và phát sự kiện ngoài đoạn bị chạy lại. Cập nhật `user_facts`, hiểu và định tuyến lại. Câu hỏi nối tiếp độc lập luôn là run mới trên release hiện hành.

**Giới hạn chờ làm rõ (PROPOSED).** Mỗi thread chỉ có một yêu cầu đang chờ. Dùng run và ID sự kiện `clarify` để nhận đúng câu trả lời. Trong lúc chờ, yêu cầu mới trên cùng thread báo xung đột và cho phép trả lời hoặc dừng lượt cũ. Hết thời gian chờ cấu hình được (giá trị `TBD`) thì đóng lượt chờ, nhả đích, vô hiệu hóa yêu cầu cũ. Xử lý resume, hủy và hết hạn bằng chuyển trạng thái có điều kiện để chỉ một thao tác thắng. Không xóa lịch sử vì quá hạn hỏi lại. Khi API khởi động lại, phục hồi liên kết các lượt chờ còn hạn từ PostgreSQL và checkpoint trước khi cấp đích cho Builder.

**Báo sai.** Trước khi gửi, thông báo ai sẽ thấy dữ liệu. Gắn phản hồi với `message_id`, `release_id` và Citation. Hàng đợi chỉ chiếu câu hỏi gốc, câu viết lại, câu trả lời, căn cứ, release và ghi chú của lượt được gửi. Không cấp liên kết đọc toàn hội thoại. Báo sai khởi tạo lượt tìm lại có mục tiêu trên luồng bình thường, qua đủ kiểm chứng. Giữ căn cứ cũ để đối chiếu. LEGAL_OFFICER hoặc ADMIN phân loại lỗi dữ liệu, truy xuất, diễn giải, ngoài phạm vi và ghi chú xử lý. Phản hồi không tự sửa đồ thị.

## 5. Module AI

### Từ ngữ cảnh tới quyết định

Theo [AI_PIPELINE](AI_PIPELINE.md), giữ Conversation State trong LangGraph. State chứa dữ kiện và nguồn gốc, tóm tắt, nhiệm vụ, EvidenceItem, Claim, tín hiệu kiểm chứng, bộ đếm, quyết định và kết quả. Không chứa secret, driver, toàn bộ lịch sử hoặc corpus. Backend và client không phụ thuộc tên node.

| Module | Interface nội bộ | Implementation được giấu |
|---|---|---|
| `runtime` | Lệnh đã kiểm → luồng ở §4 | Chọn nhánh, quản lý checkpoint, interrupt, vòng lặp, hủy, Budget và vết run. Không chuyển token thô của model ra ngoài. |
| `planning` | Câu hỏi và ngữ cảnh → câu độc lập, ý định, dữ kiện, đường trực tiếp hoặc kế hoạch có kiểu | Quy tắc trước, sau đó structured output. Chia theo nhiệm vụ. Chào hỏi, tra nguyên văn, truy xuất đơn giản đi trực tiếp. Nhiều ý định dùng Template Planner. |
| `retrieval` | Yêu cầu tra cứu hoặc nhiệm vụ, đích đã giữ, dữ kiện, ngày → EvidenceItem và phần thiếu hoặc lỗi nguồn | Exact, Vector, Full-text, traversal, RRF, chọn phiên bản qua Legal Rules và đọc lại nguyên văn. Chỉ mẫu truy vấn đăng ký, tham số được kiểm, giao dịch đọc. |
| `rules` | Legal Rules kiểm dữ kiện và căn cứ → kết quả, lý do, dữ kiện thiếu. Decision Policy nhận tín hiệu → quyết định và mã lý do | Hai bảng xác định có phiên bản, không I/O, không gọi LLM. Dữ liệu quy tắc suy luận pháp lý phải có nguồn, phiên bản và release. |
| `answer` | Quyết định, dữ kiện, EvidenceItem → kết quả đã kiểm hoặc lỗi từng Claim để xử lý lại | Sinh có cấu trúc, Citation Verification, Answer Verifier, mẫu khuyến cáo, liên hệ. Bản nháp luôn riêng trong AI. |
| `memory` | Chủ sở hữu và thread → ngữ cảnh. Lượt hoàn tất → cập nhật mục được phép | Ghép ngữ cảnh, tóm tắt, lọc, mã hóa, lưu và xóa. Không tự truy vấn hồ sơ tài khoản. |

**Kế hoạch và hạn mức.** Dùng Task Registry khai báo đầu vào, đầu ra, công cụ được phép và tiêu chí xong. Kiểm đủ dữ kiện đầu vào, bao phủ yêu cầu, phụ thuộc hợp lệ và không vòng. Dùng [graphlib.TopologicalSorter](https://docs.python.org/3/library/graphlib.html) cho phần DAG và LangGraph cho điều phối. Không dispatch nhiệm vụ thiếu schema đầu ra. Chạy song song có giới hạn khi độc lập. REPLAN chỉ tái dùng kết quả còn đúng đầu vào, ngày và release. Chưa tách Specialist đầy đủ. Nếu bổ sung LLM Planner ở P7, dùng chung Task Schema, Task Registry, Plan Validator và Executor. Kế hoạch lỗi thì sửa trong hạn mức hoặc dùng Template Planner. Không cho Planner bỏ qua Decision Policy và Answer Verifier.

Trước từng công cụ hoặc lần suy luận, kiểm Budget chung theo AI_PIPELINE §8, kể cả tác vụ song song. Giới hạn vòng, công cụ, song song, độ sâu, sinh lại, ứng viên, token vào/ra, hỏi lại và deadline. Giá trị `TBD`, traversal mặc định một bước. Hàng đợi hữu hạn, đầy hoặc chờ quá hạn trả `UNAVAILABLE`. Hết hạn mức suy luận chỉ giữ phần đã kiểm chứng. Không dùng hết hạn mức để hợp thức hóa bản nháp.

**Tìm căn cứ.** Tra theo số hiệu hoặc điều khoản có thể trả nguyên văn không cần LLM sinh. Hybrid Retrieval mặc định dùng cả bốn kênh. Full-text tách âm tiết, giữ dấu, không lọc từ dừng, ưu tiên cụm từ. Tìm trên mọi phiên bản, quy về LegalUnit, gộp hạng RRF, chọn LegalUnitVersion tại `as_of`, đọc lại tiêu đề, chương, điều cha, nguyên văn và SourceFragment. Ghi chú nếu khớp từ ở phiên bản cũ. Điểm xếp hạng không chứng minh Claim. Giữ quy định chung khi ưu tiên quy định riêng. Không tìm Internet.

**Legal Rules.** Ưu tiên ngày áp dụng được nêu, rồi `event_date`, mặc định ngày hỏi. Tách khỏi ngày ban hành, `recorded_at` và ngày kích hoạt release. Kiểm tác động toàn bộ/từng phần, TransitionRule, Subject, Organization và điều kiện theo phiên bản. Khi chưa đủ dữ kiện, quy tắc hoặc quy ước ở ngày biên thì trả `UNKNOWN`. Nhãn `audience` cấp văn bản chỉ để ưu tiên. Phân biệt quy định bổ sung và xung đột, thẩm quyền và thứ bậc tổ chức. Không tự suy ra văn bản mới hơn hoặc riêng hơn luôn thắng.

**Decision Policy.** Thứ tự đề xuất theo AI_PIPELINE §6.2. Kiểm trong giới hạn trước khi hạ quyết định. Tách quyết định nội bộ khỏi trạng thái lưu và phát.

| Ưu tiên và tín hiệu | Hành động | Trạng thái hoặc bước kế |
|---|---|---|
| 1. Nguồn hoặc công cụ bắt buộc không khả dụng | `UNAVAILABLE` | `UNAVAILABLE`, lỗi nguồn là `source_unavailable` |
| 2. Ngoài phạm vi | `ABSTAIN` | `ABSTAINED` với `out_of_scope` |
| 3. Điều kiện từ căn cứ cần dữ kiện người dùng, đã tìm trong câu hỏi, state và memory, còn lượt | `CLARIFY` | `CLARIFY`, hỏi đúng dữ kiện thiếu |
| 4. Thiếu căn cứ từ nguồn, còn khả năng tìm | `RETRIEVE_MORE` | Truy xuất có mục tiêu, lập kế hoạch lại nếu cần |
| 5. Xung đột chưa giải quyết | `PARTIAL` hoặc `ABSTAIN` | Nêu xung đột, giữ phần chắc chắn hoặc `ABSTAINED` với `conflict` |
| 6. Đủ mọi Claim bắt buộc, quy tắc và trích dẫn đạt | `ANSWER` | Chỉ `ANSWERED` sau H1 |
| 7. Chỉ một phần đủ sau vòng lặp | `PARTIAL` | `PARTIAL` sau H1, chỉ rõ phần thiếu |
| 8. Không còn phần đủ căn cứ | `ABSTAIN` | `ABSTAINED` với `missing_data`, `unresolved_reference` hoặc `insufficient_evidence` |

**H1 bắt buộc.** Sinh Claim và phần diễn đạt gắn `evidence_refs`. Kiểm từng câu có Claim, đối chiếu đúng nguồn, phiên bản, hiệu lực, điều kiện, số và ngày. Answer Verifier kiểm hỗ trợ ngữ nghĩa từng Claim, phương pháp `EXPERIMENTAL`. Không chạy được bước bắt buộc thì không cho qua. Sửa hoặc bỏ phần lỗi, sinh và kiểm toàn bộ lại trong hạn mức. Còn phần đạt thì nêu rõ giới hạn, nhất là các bước quy trình, hồ sơ và Form. Nếu thiếu văn bản đích chỉ nêu dẫn chiếu đã xác minh, khuyên tra bản chính thức. Hệ thống tạo Citation từ căn cứ đã đọc lại.

**Diễn đạt.** Hiển thị giả định có ảnh hưởng và phần chưa đủ. Tự xưng “Trợ lý”, dùng “Anh/Chị” hoặc trung tính, tùy chỉnh được, không hỏi giới tính. Gắn mẫu khuyến cáo cho `ANSWER` và `PARTIAL` có kết luận về quyền lợi, nghĩa vụ, điều kiện hưởng. Khi cần liên hệ, ưu tiên đơn vị trong căn cứ kèm Citation, sau đó đầu mối theo Topic ghi rõ là gợi ý, cuối cùng nói chưa xác định. Backend cung cấp thông tin vận hành theo §3 để điền liên hệ, thiếu thì chỉ nêu tên. Không tự đoán đơn vị.

### Memory và quyền xóa

Theo [MEMORY §§3–10](MEMORY.md), dùng `AsyncPostgresSaver` với `thread_id` không chứa thông tin cá nhân, một-một với `conversation_id`. Mọi lần truy cập kiểm người dùng từ phiên. Dùng serializer mã hóa của LangGraph nếu tương thích và thư viện `cryptography` cho nội dung cần bảo vệ ở mức ứng dụng, gồm tin nhắn, checkpoint, tóm tắt và giá trị memory.

- Nạp số lượt gần nhất vừa context window, tóm tắt lượt cũ bằng Local LLM khi cần. Giữ chủ đề, dữ kiện, văn bản đã nhắc và câu hỏi còn mở. Ưu tiên đối tượng nêu trong câu hỏi, kể cả hỏi thay. Hồ sơ và memory chỉ là giả định. Không dùng kết luận cũ làm căn cứ.
- Sau lượt hoàn tất, Local LLM đề xuất mục có cấu trúc. Kiểm schema, danh sách cho phép và mẫu nhạy cảm trước khi ghi `PostgresStore`, namespace `user:{user_id}`. Chỉ giữ vai trò công tác, đơn vị khác hồ sơ, sở thích trình bày và chủ đề/văn bản theo dõi. Loại định danh, liên hệ cá nhân, tài chính cá nhân, sức khỏe, kỷ luật, khiếu nại, mật khẩu, OTP và kết luận pháp lý. Ghi nguồn hội thoại, tin nhắn và thời điểm. Trùng khóa lấy lần cập nhật cuối.
- Xóa hội thoại thì ngừng run đang ghi, xóa ngay lịch sử, tóm tắt, nội dung lượt trong hàng đợi phản hồi, bộ đệm sự kiện và checkpoint qua `delete_thread`. Không báo thành công nếu chỉ xóa được một phần. Dọn lại an toàn khi lỗi. Long-term Memory có vòng đời riêng. Xóa mục hoặc toàn bộ có hiệu lực ngay, kiểm trước khi ghi để tác vụ cũ không tái tạo mục vừa xóa. Không có công tắc ghi nhớ hay màn hình Consent Management. Ghi dấu xóa theo §9 để việc khôi phục không đảo ngược yêu cầu xóa. Khi resume, nạp lại memory hiện hành.

### Model Provider Abstraction

Theo [ADR-0001](adr/0001-hai-che-do-mo-hinh.md) và [MODEL_SERVING](MODEL_SERVING.md). Cấu hình theo vai trò router, planner, generator, judge, embedding, reranker. Chụp cấu hình dùng cho run/job gồm provider, engine, model id và phiên bản, khả năng, context window, tham số sinh và cờ đã triển khai. Endpoint có thể đổi theo phiên. Chỉ adapter biết SDK và giao thức.

| Port | Vào → ra | Khi lỗi hoặc tắt |
|---|---|---|
| `ChatModelPort` | `generate`, `stream`, `structured` nhận thông điệp và giới hạn, trả nội dung nội bộ hoặc kết quả theo schema cùng thống kê sử dụng | Kiểm Pydantic, thử lại hữu hạn trên cùng model, dùng nhánh xác định nếu hợp lệ hoặc `UNAVAILABLE`. Hủy truyền tới yêu cầu đang chạy. |
| `EmbeddingPort` | Lô nội dung → vector theo thứ tự và số chiều đã khai báo | Lệch cấu hình hoặc lỗi thì dừng build hoặc trả `UNAVAILABLE` khi cần truy xuất. Đổi model cần release mới. |
| `RerankerPort` | Truy vấn và ứng viên → thứ tự đề xuất | `EXPERIMENTAL`. Tắt hoặc lỗi thì giữ RRF. Không buộc có server reranker trong MVP. |

Dùng adapter tương thích OpenAI cho vLLM trên Colab Pro, Ollama dự phòng qua cấu hình. Một container embedding CPU trên laptop dùng chung cho API và Builder. Local là chế độ chính. API model chỉ test luồng khi chọn rõ, không tự chuyển khi local lỗi. Chỉ dùng Cloud API với bộ dữ liệu thử nghiệm riêng được phép gửi ra ngoài, gồm cả ngữ cảnh và căn cứ. Cấu hình thử không nối với dataset chính thức, release phục vụ người dùng, hội thoại hoặc memory thật. Không thêm module quản lý quyền hay bộ lọc retrieval theo chế độ. Adapter giả chỉ lắp trong test (§8).

## 6. Builder và Graph Release

**Interface duy nhất giữa hai tiến trình** là job và registry PostgreSQL. Xem [KG_BUILDER](KG_BUILDER.md) và [ADR-0005](adr/0005-release-hai-instance-neo4j.md). Backend kiểm quyền, tạo job tham chiếu đầu vào bất biến, cấu hình build và đích staging do hệ thống cấp. Worker nhận việc bằng [SELECT FOR UPDATE SKIP LOCKED](https://www.postgresql.org/docs/current/sql-select.html), ghi nhận quyền xử lý rồi kết thúc giao dịch ngắn. Không giữ khóa hàng trong lúc embedding. Trả tiến độ, lỗi theo bản ghi, báo cáo, diff và descriptor qua registry. Không có endpoint Builder.

| Module | Interface nội bộ và trách nhiệm |
|---|---|
| `intake` | Tham chiếu snapshot → thông tin khái niệm ở KG_BUILDER §3 hoặc lỗi. Cô lập cách đọc định dạng bên ngoài. Adapter thật bị chặn. |
| `plan` | Thông tin đã tiếp nhận và cấu hình → GraphPlan có thứ tự ổn định hoặc lỗi. Kiểm manifest/hash, trường, tham chiếu, khoảng thời gian và quyền trước ánh xạ. Giải trùng bằng quy tắc, giữ định danh và provenance. |
| `writer` | GraphPlan và quyền ghi staging → kết quả ghi theo lô. Quản lý phiên bản schema, fingerprint, ràng buộc và index. Tạo embedding qua port. Kiểm GraphLock, phạm vi và đích trước ghi. |
| `verify` | Kết quả staging và GraphPlan → báo cáo xác minh, diff, bản chiếu tổ chức và descriptor. Chỉ worker ghi kết quả build. Không tự xác nhận nội dung hoặc kích hoạt. |

**Kiểm quyền sử dụng trước khi lập chỉ mục.** Loại tài liệu bị hạn chế hoặc chưa xác định quyền khỏi Graph Release, vector index và hỏi đáp. Chỉ giữ metadata ở registry nếu được phép công bố, không lưu nguyên văn hay tạo embedding cho phần bị loại. Không sửa dữ liệu nguồn để vượt lỗi.

**Quy tắc dựng** theo [KNOWLEDGE_GRAPH §§3–8](KNOWLEDGE_GRAPH.md), ở mức khái niệm.

- Phân biệt LegalDocument, LegalUnit và LegalUnitVersion. Số và nhãn điều khoản thuộc phiên bản. Truy nguyên qua `SOURCED_FROM` và tác động tạo phiên bản. DocumentVersion là mở rộng. Quyết định ban hành kèm theo và văn bản kèm là hai LegalDocument nối `PROMULGATES`, có thể chung SourceFile, khác SourceFragment. Ưu tiên hiệu lực riêng, chỉ kế thừa khi có căn cứ rõ.
- Áp dụng trọn bảng E-04 ở KG_BUILDER §3.2. Phân biệt `BASED_ON`, `CITES`, `GUIDES`, `CONSOLIDATES` và TransitionRule. LegalEffect có tám loại `AMEND`, `SUPPLEMENT`, `REPLACE`, `REPEAL`, `EXPIRE`, `SUSPEND`, `RESUME`, `CORRECT`. Giữ `source_label` khi chưa phân loại và `UNDETERMINED` khi không khớp đích DOCUMENT/UNIT. Đánh dấu chờ xác minh, không suy luận hiệu lực. Chỉ gắn `TERMINATES` hoặc `PRODUCES` cho thay đổi nội dung đã xác minh. Bản ghép chưa xác minh thì trích cả gốc và sửa đổi.
- Gắn Subject và điều kiện nguyên văn có nguồn với phiên bản. Giữ lịch sử Organization, Function và căn cứ theo thời điểm. Khi cần có thể tra điều khoản về chức năng theo E-08. Procedure có phiên bản, chỉ tách ProcedureStep khi nguồn nêu bước. Đề xuất của Local LLM phải qua xác minh trước khi dùng để kết luận.
- Tách phụ lục quy định (`APPENDIX`) khỏi Form có phiên bản, nguồn, hiệu lực và quan hệ thay thế riêng. Phân biệt đính kèm, ban hành, sử dụng và bắt buộc. Chỉ gắn `REQUIRES_FORM` khi có căn cứ. Cảnh báo khi chưa rõ nguồn hoặc hiệu lực. Không đưa dữ liệu cá nhân, hội thoại, memory hay phản hồi vào đồ thị.

**Ghi và xác minh.** Dựng lại toàn bộ trên đích rảnh. Tái dùng embedding khi hash nội dung, model, số chiều và chuẩn hóa khớp. Trong File Storage, lưu riêng vector có thể tái dùng và danh sách định danh, hash của node và quan hệ theo release. Không sửa snapshot. Nhờ đó Builder tính diff với bản đang phục vụ mà không đọc Neo4j active. Ghi rõ release dùng làm mốc so sánh. Không đưa thời điểm chạy, ID job hoặc ID lần dựng vào hash kế hoạch logic.

1. `Draft → Validated → Planned`. Lỗi đầu vào làm release `Failed`. Phân biệt vi phạm hợp đồng với bản ghi phải loại theo quyền sử dụng.
2. `Planned → Writing → Readback`. Chỉ một writer mỗi đích. Kiểm đích còn thuộc job, không active, không run nào giữ. Dùng Neo4j Python Driver với giao dịch có giới hạn, `MERGE` theo định danh, ghi node rồi đọc lại đủ mới ghi quan hệ. Lặp lại không nhân đôi. Không trộn dữ liệu còn sót từ lần dựng trước.
3. `Readback → Verified` khi đạt hợp lệ, toàn vẹn, nhất quán. Đối soát số lượng và mẫu với plan, phiên bản chồng lấn không giải thích được, provenance, vector, index ONLINE và cấu hình analyzer đã khai báo. Kiểm tra bắt buộc sai thì `Failed`, giữ active cũ. Job bị gián đoạn cần đối soát quyền ghi và đích trước khi thử lại. Benchmark chưa chặn kích hoạt.
4. Ghi descriptor gồm `release_id`, snapshot hash, schema fingerprint, plan hash, phiên bản Builder, profile embedding và dimension, cấu hình full-text, trạng thái index, số node/cạnh, báo cáo và diff. Lưu dấu người, thời điểm tại từng bước phê duyệt, kích hoạt và rollback. Giữ descriptor mọi release.

**Kiểm schema trên tập thử.** Builder chạy bộ tám câu hỏi năng lực ở KNOWLEDGE_GRAPH §9 qua các truy vấn đã đăng ký, ghi kết quả từng câu trong báo cáo. Đề xuất phân biệt ca đã đạt, ca sai và ca chưa kiểm được vì thiếu dữ liệu hoặc truy vấn. Ca chưa kiểm không tính đạt. Ở P2, kiểm trên phạm vi release tối thiểu, không bỏ qua lỗi toàn vẹn hay nhất quán. Theo KNOWLEDGE_GRAPH §1.1, chỉ mở rộng toàn dataset sau khi đạt đủ tám câu trên tập thử thật. Không biến việc triển khai toàn bộ P3–P4 thành điều kiện để thử P2.

**Đổi đích R1'.** Hai instance Neo4j Community `neo4j-blue` và `neo4j-green`. Đề xuất backend yêu cầu script vận hành bật/tắt đúng đích đã đăng ký. Chỉ dùng đích sẵn sàng và khớp descriptor. Không chuyển Docker socket hay thông tin kết nối cho client.

- LEGAL_OFFICER hoặc ADMIN xác nhận `Verified → Approved`. ADMIN kích hoạt `Approved → Active`. Một người có thể làm cả hai. Giao dịch khóa con trỏ, kiểm lại trạng thái, đổi active cũ thành `Retired`, chuyển con trỏ và bản chiếu tổ chức tương ứng, ghi audit. Lỗi thì giữ nguyên con trỏ. Nội dung release bất biến.
- Khi nhận run, đọc con trỏ và ghi liên kết run–release–đích dưới cùng cơ chế khóa. AI luôn dùng đúng instance và cấu hình embedding gắn với release đó. Tra cứu độc lập cũng giữ đích trong thời gian đọc. Không đọc lại con trỏ giữa lượt. Khi đang xử lý hoặc chờ làm rõ, không tái dùng đích cho build. Không giữ giao dịch SQL mở để chờ người dùng. Nhả khi xong, hủy hoặc dọn run. Đánh đổi của đề xuất §4 là nếu còn run chờ ở đích cũ, lần build kế tiếp phải chờ. Vẫn có thể phục vụ run mới trên đích mới.
- Chỉ tắt instance rảnh khi không còn người đọc, không build và không cần rollback. ADMIN rollback `Retired → Active` bằng cách bật lại đích cũ còn nguyên, kiểm sẵn sàng và đổi con trỏ như trên, không gọi Builder. Đánh dấu câu trả lời thuộc release lỗi để rà theo `release_id`. Đích đã bị ghi đè thì không rollback nhanh được. Phải khôi phục từ snapshot còn lưu, dựng và xác minh lại trước khi đưa vào phục vụ.

## 7. Phần chờ dataset

**Bị chặn** mô tả phụ thuộc công việc, không phải nhãn quyết định hay trạng thái issue. Chỉ nhận thông tin khái niệm. Không đặt tên trường, định dạng tệp, quy tắc sinh ID hoặc cấu trúc snapshot thay tác giả. Không đọc thư mục dataset, OCR, parse hay chuẩn hóa dữ liệu nguồn.

| Phụ thuộc | Có thể thiết kế và kiểm bằng dữ liệu cấu trúc trong test | Chỉ mở phần tích hợp khi có |
|---|---|---|
| B-01, K-19 | Luồng job, lỗi theo bản ghi, kiểm hash, loại theo quyền | Cách bàn giao, phiên bản snapshot, manifest và cách khai báo quyền. Chặn adapter thật. |
| B-02, B-05, B-09 | Tham chiếu bất biến, liên kết Citation, nguyên tắc giữ lịch sử | Cấu trúc điều khoản và văn bản phi cấu trúc, metadata cuối, định danh và đánh số lại. Chặn ánh xạ thật, `unit_path`, schema vật lý cuối. |
| B-03, B-04 | Bảng thời gian, tác động, chuyển tiếp, nhánh thiếu dữ kiện | Mức phiên bản và tác động có thật, nguồn đã xác minh. Quy ước biên `effective_to` còn `TBD`. |
| B-06 | Quyền, lưu tệp theo hash, quản lý khai báo, lịch sử sửa, xem báo cáo | Đường từ upload/hiệu chỉnh tới dữ liệu có cấu trúc. Chặn endpoint upload và khép kín J4. Không tự chọn pipeline. |
| B-07, B-08, B-10 | Điều kiện chưa rõ, đề xuất chờ duyệt, tách Form, bản chiếu đơn vị | Mức gán nhãn, trích xuất bảng, quan hệ, định danh và liên hệ thực tế. Giữ phần đã chốt về nguồn tổ chức, Form và xác minh. |
| B-11, C-07, B-12, K-18 | Kiểm mức thiếu căn cứ, hành vi ngoài phạm vi | Phạm vi nguồn thực tế và tập thử văn bản thật được phép theo KNOWLEDGE_GRAPH §1.1. Chặn kiểm chứng schema, mẫu traversal, index và nghiệm thu pháp lý trên dữ liệu thật. |

**P1 không cần Graph Release giả.** Dùng câu hỏi phi pháp lý về khả năng của Trợ lý để kiểm đường client → API → model → tiến trình → kết quả an toàn. Chưa có đích active thì không tạo `release_id` giả. Đề xuất cho phép giá trị rỗng ở luồng P1 chưa có release. Yêu cầu cần nguồn trả `UNAVAILABLE` khi hạ tầng nguồn chưa sẵn sàng. CI dùng adapter giả. Nghiệm thu đường local của P1 vẫn cần model local nhỏ. P5 có thể làm giao diện và hợp đồng đã biết sau P1, chưa nghiệm thu trọn J1–J7 khi thiếu dữ liệu.

## 8. Ba seam kiểm thử

**CONFIRMED theo [Testing Decisions trong spec](../.scratch/ctu-ai-assistant-mvp/spec.md#testing-decisions)**. Hai seam chính và một seam phụ. Kiểm qua cùng interface với caller. Không kiểm thứ tự gọi hàm, tên node, chi tiết bảng hoặc dựng bộ test riêng cho từng lớp bọc.

| Seam | Cách kích thích | Quan sát và tiêu chí |
|---|---|---|
| 1. Public API REST + SSE | `tests/api` gọi ứng dụng FastAPI qua HTTP, đọc stream thật cho reconnect/hủy. Đổi tài khoản, vai trò, cấu hình, ngắt mạng hoặc dừng phụ thuộc. | Ma trận quyền, cách ly, thông báo lần đầu, vòng đời phiên, lịch sử, memory, xóa checkpoint qua hành vi resume, phản hồi chỉ một lượt, job dọn, trạng thái release. Hai client thấy cùng run. Không gọi thêm model khi gửi trùng hoặc nối lại. |
| 1. Hành vi AI qua cùng Public API | Kịch bản adapter khớp, thiếu hoặc sai căn cứ, sai số, lỗi bắt buộc, hết hạn mức, cờ tắt. Dùng Graph Release thử từ fixture cô lập hoặc tập thử thật được phép. | Thứ tự SSE, không lộ bản nháp, Citation đúng phiên bản, resume đúng lần, hết hạn chờ nhả đích, từ chối resume cũ, mọi nhánh/mã lý do ở §5, không fallback cloud. Đổi active giữa run vẫn giữ release cũ. Không cần endpoint test. |
| 2. Job Builder | `tests/builder` đưa việc qua bảng job, chạy worker, đọc registry, báo cáo và kết quả staging. | Hỏng đầu vào, loại theo quyền, E-04, giữ nhãn gốc và phạm vi chưa xác định, plan hash và định danh ổn định khi chạy lại cùng đầu vào/cấu hình, tái dùng embedding, báo cáo từng câu hỏi năng lực, lỗi không ảnh hưởng active. |
| 3. Decision Policy và Legal Rules | `tests/rules` truyền bảng tín hiệu có version, dữ kiện và căn cứ cấu trúc. Không cần DB, LLM hoặc LangGraph. | So đầu ra, lý do và dữ kiện thiếu. Bao phủ ưu tiên chồng nhau, thời gian, chuyển tiếp, `UNKNOWN`, xung đột, số/ngày. Không nhân toàn bộ ma trận qua HTTP. |

**Cách dựng môi trường.** Dùng `pytest` và testcontainers với PostgreSQL và Neo4j thật, hai instance cho ca chuyển đích. Không mock DB. Dùng filesystem tạm cho File Storage. Chỉ thay phụ thuộc thực sự biến đổi tại nơi ghép.

- `tests/fakes` cung cấp adapter theo kịch bản cho `ChatModelPort`, `EmbeddingPort`, `RerankerPort`. Trả structured output hợp lệ hoặc sai, vector ổn định, thứ tự, lỗi, chờ và hủy có kiểm soát. Có thể đếm lần gọi để phát hiện chạy lại. Không thay Decision Policy, Verifier hay toàn bộ AI bằng mock. Không thêm chế độ chạy thứ ba.
- `tests/fixtures` cung cấp dữ liệu giả lập cho toàn bộ luồng kiểm thử đầu-cuối (CONFIRMED). Adapter test tạo đầu vào thử theo khái niệm, không quyết định hợp đồng dataset thật. Dùng riêng PostgreSQL, Neo4j, registry, File Storage và cấu hình test. Không dùng chung volume hay thông tin kết nối với môi trường phục vụ người dùng.
- Tại seam 2, chạy job Builder với snapshot thử, kiểm Knowledge Graph và báo cáo. Qua seam 1, dùng đúng vai trò phê duyệt và kích hoạt Graph Release thử. Gửi câu nhiều vế để Template Planner lập kế hoạch, Retrieval lấy căn cứ, Decision Policy xử lý và Answer Verifier kiểm từng Claim. Dùng adapter giả tạo lỗi số liệu và lỗi ngữ nghĩa, quan sát SSE, Citation và kết quả lưu. Giữ seam 3 cho bảng quyết định.
- Hủy môi trường sau test. Không đưa fixture, index, snapshot hoặc release thử vào dataset chính thức, image chạy thật, bản sao lưu vận hành hoặc Graph Release phục vụ người dùng. Không suy ra độ đúng pháp lý hay chất lượng model từ fixture. Tách riêng ca nghiệm thu dùng tập thử thật theo B-12. Không mặc định fixture được phép gửi lên Cloud API.
- Kiểm tra import, build, phục hồi và thử tải là kiểm tra kỹ thuật bổ trợ. Kiểm thử giao diện J1–J7 là `PROPOSED`, công cụ `TBD`. Hợp đồng client vẫn kiểm tại seam 1.

## 9. Vận hành và CI

Theo [TECH_STACK](TECH_STACK.md), [DEPLOYMENT](DEPLOYMENT.md), [PERFORMANCE](PERFORMANCE.md) và [EVALUATION](EVALUATION.md). Dùng công cụ sẵn có, kiểm tương thích rồi mới chọn phiên bản lúc triển khai.

- **Môi trường.** Docker Compose trên laptop Windows/WSL 2 chạy reverse proxy, Web tĩnh, API, kg-builder, PostgreSQL, hai đích Neo4j và embedding. vLLM chạy trên Colab Pro khi demo hoặc đánh giá, endpoint cấu hình theo phiên, cache trọng số trên Drive. Chỉ mở reverse proxy cho người dùng qua tunnel HTTPS tạm thời, bắt buộc đăng nhập và rate limit. Secret qua biến môi trường hoặc Docker secrets, ngoài Git, image và log.
- **An toàn.** Giới hạn độ dài đầu vào, tách chỉ thị khỏi câu hỏi, memory và văn bản, chỉ dùng công cụ đọc có schema. Khi B-06 mở, kiểm kích thước, loại tệp, tên và quyền trước lưu. Ghi audit đăng nhập, mật khẩu, tài khoản, vai trò, văn bản, build, xác nhận, đổi release, cấu hình và model profile.
- **Đo lường.** AI trả thống kê kỹ thuật cùng kết quả, backend bổ sung thời gian hàng đợi, tiến trình đầu, nội dung đã kiểm đầu tiên và tổng thời gian. Lưu vết run trong PostgreSQL gồm độ trễ từng bước, token, số lần gọi, provider, profile, model id/phiên bản, release, đường xử lý, cấu hình truy xuất, cờ, chỉ số truy xuất, phiên bản và kết quả Decision Policy, trạng thái, lỗi và mã lý do. Chỉ ghi trường kỹ thuật đã chọn, không câu hỏi, câu trả lời hay memory. Log JSON mang `request_id`, che mẫu nhạy cảm. Báo sức khỏe, p50/p95, hàng đợi, lỗi build và GPU/KV cache từ `/metrics` khi vLLM bật. Không thêm container quan sát.
- **Tích hợp offline.** `ai.offline` nhận một câu hỏi độc lập, `release_id`, `as_of` và cấu hình cố định, trả kết quả cùng vết kỹ thuật. Gọi chung runtime, không qua tài khoản, hội thoại hay memory cá nhân, không có endpoint public. Chỉ chạy trên đích phục vụ đã chuẩn bị đúng release. Nếu không khớp, báo không khả dụng, không tự đổi release hay đọc staging. MVP dừng ở interface này.
- **Dọn dữ liệu.** Tác vụ định kỳ trong backend, dùng lại thao tác xóa ở §5. Mặc định hội thoại và checkpoint 180 ngày từ hoạt động cuối, Long-term Memory 365 ngày từ cập nhật cuối, vết run 90 ngày, audit 365 ngày. Cấu hình được. Xóa theo yêu cầu có hiệu lực ngay. Sự kiện SSE có vòng đời riêng ở §4.
- **Phục hồi.** Script `backup` và `restore` dùng `pg_dump -Fc` hằng ngày, giữ 7 bản theo cấu hình và dùng `pg_restore` sau giải mã. Mã hóa bằng `age`, lưu ngoài volume chạy, khóa riêng có bản sao tách biệt. Mặc định giữ nóng snapshot hai release gần nhất. Nén và mã hóa riêng snapshot cũ cùng tệp nguồn ngoài vòng 7 bản. Kiểm mở được trước khi xóa bản nóng. Dọn bản lưu khi hết tham chiếu hội thoại và ngoài nhóm giữ nóng. Không dump Neo4j, dựng lại từ snapshot. Thử khôi phục một lần với bản mã hóa, đối chiếu hash, descriptor, khả năng giải mã và đọc lại. Không WAL hay màn hình sao lưu.
- **Sau yêu cầu xóa (J-03).** Dùng luồng xóa và script hiện có trong thiết kế. Đề xuất backend ghi bền vững dấu xóa tối thiểu ngoài dump trước khi báo thành công. `backup` giữ nhật ký độc lập. `restore` phục hồi cô lập, áp dụng lại dấu đúng chủ sở hữu, phạm vi và mốc xóa, dọn hết hạn và đối soát. Khi thiếu nhật ký hoặc kiểm tra lỗi, giữ hệ thống đóng. Dùng ca phục hồi hai tài khoản ở [DEPLOYMENT §4](DEPLOYMENT.md#4-sao-lưu-và-khôi-phục).
- **CI.** GitHub Actions khi push/PR. Dùng `ruff`, `mypy`, ESLint, kiểm sinh client từ OpenAPI, `pytest`, `docker build` không push, `pip-audit`, `npm audit` và cấu hình Dependabot. Dùng [Import Linter](https://import-linter.readthedocs.io/en/stable/contract_types/) để cấm phụ thuộc ngược, bảo vệ module nội bộ theo §2 và phát hiện vòng import. Kiểm quyền truy cập dữ liệu bằng hành vi ở §8. CI thường không tải LLM lớn, kiểm model thật qua workflow riêng khi cần. Không CD.
- **Kiểm tra P6.** Thử prompt injection trực tiếp và gián tiếp theo SECURITY §6. Tải theo PERFORMANCE §5 với câu tự soạn, gồm một người, tăng dần, đột biến, hỏi trong lúc build và đổi release giữa run. Công cụ k6 hoặc Locust còn `TBD`. Tải demo 1–5 người đồng thời. Không lấy 5/30 giây làm tiêu chí đạt.

## 10. Bàn giao cho to-tickets

Đọc [quy ước issue](agents/issue-tracker.md), [ROADMAP](ROADMAP.md) và [spec](../.scratch/ctu-ai-assistant-mvp/spec.md). Mỗi ticket sau này là một lát hành vi có đầu ra quan sát được, ghi story, module chủ trì, interface, điều kiện trước, seam, ca đạt và ca lỗi. Khi có cả logic độc lập lẫn tích hợp đang chờ, tách hai phần. Không gán `ready-for-agent` cho phần còn phải đoán dữ liệu. Không tạo ticket riêng cho từng tệp.

Giữ năm trạng thái triage. Khi bắt đầu ticket chuyển `Status:` sang `in-progress`, khi đạt tiêu chí và ghi kết quả kiểm tra thì chuyển `done`. Ticket kiểm thử fixture có thể hoàn tất trong lúc ticket tích hợp thật còn chờ. Không đổi trạng thái spec.

### Phụ thuộc và điều kiện hoàn thành đề xuất

| Mốc | Điều kiện trước | Kết quả để nghiệm thu |
|---|---|---|
| P1 | Được phép viết mã. Không phụ thuộc dataset. | Compose, CI, tài khoản và phiên, khung client, AI tối giản, model port, SSE đầu cuối. Kiểm bằng adapter giả trước, xác nhận bằng model local nhỏ riêng. |
| P2 | P1 cho kiểm thử đầu-cuối cô lập. Tập thử thật cho tích hợp và nghiệm thu. | Từ job tới staging, kiểm tra, phê duyệt, R1', tra trực tiếp Exact/Vector và Citation đúng nguồn. Không phát kết luận chưa kiểm chứng để đạt mốc. |
| P3 | P2 với release thử cho test, release thật cho nghiệm thu. Bảng quy tắc kiểm sớm được. | Bốn kênh, RRF, thời gian, phạm vi, xung đột, làm rõ, H1 và liên hệ. J1, J3. |
| P4 | P3 | Nhiều lượt, tóm tắt, Long-term Memory, nhiều vế theo mẫu, quy trình từ căn cứ, xuất/xóa và tìm lại khi báo sai. J2, J5. |
| P5 | Sau P1, song song P2–P4 | Web và Android chung lịch sử, xem tiếp run, Web pháp chế và quản trị. Kiểm các luồng với fixture cô lập. J4 hoàn chỉnh chờ B-06 cho upload thật. |
| P6 | P4 và P5 cho nghiệm thu toàn bộ | Vết run, interface offline, quyền và cách ly, thử tải, kiểm phục hồi. Ghi vết và bảo vệ dữ liệu ngay từ lát phát sinh chúng. |

### Tra từ user story sang module

Số trong cột đầu là số thứ tự tại User Stories của spec. Một story có thể cần nhiều lát. Mức ưu tiên vẫn theo FUNCTIONAL_DESIGN §4. Các mục vận hành dùng thêm kiểm tra bổ trợ ở §9.

| Story | Nơi bắt đầu | Seam hoặc bằng chứng |
|---|---|---|
| 1, 59, 62–66, 88–90 | identity, account, transport, app | 1, phiên hai kênh và APK |
| 2–6, 28–31, 35–36 | runtime, planning, answer, chat | 1, tiến trình và H1 |
| 7–27, 37–39 | retrieval, rules, planning, answer, graph | 1 và 3, J1–J3 |
| 32–34, 46–52 | conversations, runtime, memory, transport | 1, J7 |
| 40, 67–69, 79–80 | conversations, retrieval, chat, legal | 1, J5 |
| 41–45, 72–78 | documents, files, retrieval, legal | 1 và 2, J3–J4 |
| 53–58, 60–61, 103 | memory, conversations, operations, account | 1, quyền và dọn dữ liệu |
| 70–71, 85–87, 94–95, 100, 104 | app, legal, admin, operations, audit | 1, ma trận quyền và bản chiếu |
| 81–84, 91–93, 99, 105–112 | releases, registry, builder, graph | 1 và 2, J6 |
| 96–98, 113–116 | models, runtime, operations, offline | 1, cấu hình và vết run |
| 101–102, 117–119 | operations, deploy, scripts, .github | 1 và kiểm tra §9 |

### Giữ nguyên phạm vi

- **TBD.** Nhóm B và C-07 theo §7, giá trị Budget, khoảng giữ SSE, metadata và index cuối, ranh giới Specialist, mẫu khuyến cáo và thông báo lần đầu, công cụ kiểm thử tải, engine production và người vận hành J-01. Không đặt giá trị chính thức trong ticket.
- **DEFERRED.** F-02, H-03, I-01 đến I-04, K-10, K-12. Không chọn model id, đặt SLA, xây công cụ đánh giá, rubric, benchmark, S0–S4, ablation hoặc cổng điểm release. Không lấy hội thoại hay memory cá nhân làm tập đánh giá hoặc huấn luyện.
- **EXPERIMENTAL.** Chỉ cấu hình khi đã triển khai, ghi cấu hình thực dùng. Tắt hoặc lỗi Evidence Judge thì dùng quy tắc, tắt reranker giữ RRF, tắt LLM Planner dùng Template Planner, tắt H3 giữ H1. Judge chỉ được đề nghị hạ quyết định, hỏi hoặc tìm thêm. Không tắt Answer Verifier. Giữ nguyên trạng thái các biến thể full-text, mã hóa điều kiện, gợi ý Entity Resolution bằng LLM, quantization, thinking mode, prefix caching, LoRA và các thử nghiệm khác ở tài liệu nguồn.
- **Không tự nâng mức.** FR-QA-17, cách hiển thị khung bên, cách xử lý phản bác và quyền xem audit văn bản của LEGAL_OFFICER vẫn `PROPOSED`. FR-LO-06 và thông báo release vẫn Could-have. Knowledge Gap Detection chưa bắt buộc. Chỉ xét giải pháp nâng cao P7 sau khi xong P6. H2 ngoài luận văn. Mốc khoảng 15/01/2027 nếu chưa đạt P1–P2 trên dữ liệu thật thì áp dụng thứ tự C-08, lần lượt FR-QA-12, FR-QA-07, FR-QA-06, rồi giao diện quản trị phụ. Không hạ trước mốc.
