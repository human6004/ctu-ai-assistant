# CTU AI Assistant

Trợ lý AI hỏi đáp văn bản pháp luật, quy định, quy chế và quy trình nghiệp vụ dành cho cán bộ, giảng viên Trường Đại học Cần Thơ (CTU). Hệ thống được định hướng xây dựng trên **Agentic Knowledge Graph** kết hợp **mô hình ngôn ngữ lớn chạy cục bộ (local LLM)**. API model chỉ dùng để test luồng với bộ dữ liệu thử nghiệm riêng được phép gửi ra ngoài.

> Hệ thống chỉ hỗ trợ tra cứu và giải đáp. Hệ thống không thay thế thẩm quyền quyết định chính thức của phòng pháp chế hoặc của người có thẩm quyền.

## Trạng thái dự án

- Dự án đang **lập trình theo [50 ticket MVP](.scratch/ctu-ai-assistant-mvp/README.md)**. [Ticket 01](.scratch/ctu-ai-assistant-mvp/issues/01-dang-nhap-web.md) cung cấp đăng nhập Web, hồ sơ, đồng ý xử lý dữ liệu, đổi mật khẩu và đăng xuất.
- [Ticket 02](.scratch/ctu-ai-assistant-mvp/issues/02-hoi-dap-dau-tien.md) cung cấp hỏi đáp Web qua REST và SSE, lưu hội thoại riêng trong PostgreSQL. P1 chưa kết nối nguồn văn bản.
- Các nhãn quyết định trong spec, tài liệu thiết kế và ADR vẫn có hiệu lực. Việc triển khai thử một phương án không làm thay đổi nhãn của phương án đó.
- Dataset văn bản đang được xây dựng riêng, nằm ngoài phạm vi repo này ở giai đoạn hiện tại (xem [SCOPE.md](docs/SCOPE.md#dataset-là-phụ-thuộc-bên-ngoài)).

## Chạy Web trên Windows

Cần Docker Desktop chạy Linux containers qua WSL 2. Trong PowerShell, tại gốc repo, chạy

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\deploy\start.ps1
```

Mở [https://localhost:8443](https://localhost:8443). Caddy phục vụ Web tĩnh và chuyển tiếp API. Chỉ cổng HTTPS trên loopback được công bố. Caddy dùng CA nội bộ cho máy phát triển, trình duyệt có thể cảnh báo. Script không cài CA vào Windows. Có thể xuất chứng chỉ công khai để đối chiếu hoặc cấu hình tin cậy cho môi trường phát triển bằng `docker compose -f deploy/compose.yaml cp proxy:/data/caddy/pki/authorities/local/root.crt .secrets/ctu-local.crt`.

ADMIN mặc định là `admin@example.org`. Có thể đặt `$env:ADMIN_EMAIL` trước lần cài đầu. Mở tệp cục bộ `.secrets/admin_password` để lấy mật khẩu ngẫu nhiên, đổi ngay trong hồ sơ rồi đăng nhập lại. Không chia sẻ các tệp trong `.secrets/`. Chạy lại script giữ nguyên ADMIN và mật khẩu đã đổi. Giữ các tệp kết nối PostgreSQL cùng môi trường tương ứng. Dừng bằng `docker compose -f deploy/compose.yaml down` để giữ volume.

Các giá trị thử nghiệm dưới đây thuộc phương án PROPOSED. Có thể đặt biến môi trường trước khi chạy script.

- `CTU_PORT` mặc định 8443. Đăng nhập bằng đúng tên máy `localhost`.
- `IP_LIMIT` 120 và `ACCOUNT_LIMIT` 60 trong `WINDOW_SECONDS` 60 giây. `FAILED_LIMIT` 5 lần sai trong `LOCK_SECONDS` 300 giây sẽ khóa tạm 300 giây tính từ lần sai thứ năm.
- Chỉ `POST /auth/logout` được miễn hạn mức tài khoản. Hạn mức IP và CSRF vẫn áp dụng. Nếu tab cũ phải làm mới phiên và gặp `429`, hãy đăng xuất ở tab đang giữ phiên hợp lệ hoặc chờ hết thời gian giới hạn. Nên dùng trình duyệt hỗ trợ Web Locks và BroadcastChannel để [đồng bộ phiên giữa các tab](docs/SECURITY.md#2-xác-thực).
- Nếu xác thực thành công nhưng chưa tải được hồ sơ, chọn **Thử tải lại hồ sơ**. Trang chỉ mở lại thao tác sau khi xác minh danh tính. Nếu phát hiện tài khoản đã đổi, tải lại trang để xem phiên hiện tại.
- Mật khẩu mới từ 15 đến 256 ký tự. Access token 10 phút trong bộ nhớ, refresh cookie 7 ngày, xoay khi làm mới. Đổi mật khẩu thu hồi mọi phiên của tài khoản. Câu chữ thông báo lần đầu vẫn là TBD. Chức năng thao tác trên lịch sử và bộ nhớ thuộc các ticket sau.

## Hỏi đáp Web ở Ticket 02

Sau khi chạy lệnh trên, đăng nhập và đồng ý xử lý dữ liệu để mở chat. Chọn một câu gợi ý hoặc nhập câu hỏi. Nhấn Enter để gửi, Shift + Enter để xuống dòng. Mở hồ sơ ở cuối thanh bên để đổi mật khẩu hoặc đăng xuất. Trên điện thoại, mở danh sách hội thoại bằng nút ở góc trên bên trái.

- Thử “Trợ lý làm được gì?” để nhận giới thiệu (`ANSWERED`), “Tôi được nghỉ phép bao nhiêu ngày?” để kiểm tra khi nguồn chưa sẵn sàng (`UNAVAILABLE`) và “Hôm nay thời tiết thế nào?” để xem từ chối ngoài phạm vi (`ABSTAINED`, `out_of_scope`).
- LangGraph chạy trong API, dùng quy tắc tiếng Việt và mẫu cố định đã kiểm tra. Bộ nhận diện còn giới hạn, câu chưa nhận diện được chuyển sang nhánh cần nguồn. Chưa có tra cứu pháp lý, Graph Release hay LLM thật. `release_id` để trống theo phương án PROPOSED. Chỉ kiểm thử mới lắp adapter giả vào `ChatModelPort`.
- Tải lại trang để đọc bản lưu. Nếu mất SSE, chọn **Tải lại hội thoại**. Nếu chưa nhận được phản hồi gửi, gửi lại cùng nội dung trong ô đang mở để dùng lại khóa. Không tự chạy lại lượt hỏi. Bản này chưa có dừng hoặc tự nối lại luồng.
- Nội dung tin nhắn được mã hóa ở tầng ứng dụng. Giữ riêng khóa `.secrets/message_key` do script tạo và bảo quản cùng thông tin khôi phục môi trường. Mất hoặc thay khóa sẽ khiến lịch sử cũ không thể giải mã.
- Cấu hình thử nghiệm PROPOSED gồm 2.000 ký tự mỗi câu, một worker API, `SSE_HEARTBEAT_SECONDS` mặc định 5 giây im lặng, `SSE_KEEP_SECONDS` mặc định 30 giây giữ sự kiện tạm sau khi kết thúc, `MODEL_TIMEOUT_SECONDS` mặc định 30 giây và `APP_TIMEZONE` mặc định `Asia/Ho_Chi_Minh`. Không lưu bản ghi SSE lâu dài và không giữ heartbeat trong bộ đệm phát lại. Danh sách hội thoại và tin nhắn giới hạn tạm ở 100/200 mục trước khi bổ sung phân trang cursor. Tiến trình có thể trôi qua rất nhanh khi dùng mẫu cố định.

## Giao diện USER trên Web

[Ticket 52](.scratch/ctu-ai-assistant-mvp/issues/52-ui-user.md) dùng lại Hỏi đáp, Lịch sử và Tài khoản của 01–02 trong khung 51. Lịch sử lọc theo tiêu đề trong danh sách của tài khoản đang đăng nhập. Dưới câu trả lời, chọn biểu tượng tiến trình để xem các bước SSE đã nhận trong phiên. Khi mở bản lưu, chọn biểu tượng lịch để xem ngày xét.

**Xem trước khi phát triển.** Vite dev và `deploy/test-web.ps1` bật sẵn bản mẫu. Dùng `deploy/test-web.ps1` để kiểm thử trên project Compose riêng. Giữ mặc định `VITE_UI_PREVIEW=0` khi chạy thật.

Để tự chạy bản mẫu, đặt `$env:VITE_UI_PREVIEW = '1'` trước khi chạy `deploy/start.ps1`. Cờ này chỉ cấu hình bản dựng giao diện. Nếu chưa cấu hình riêng, script vẫn dùng project Compose, volume và secrets mặc định. Hãy đặt riêng `COMPOSE_PROJECT_NAME`, `CTU_SECRET_DIR` và `CTU_PORT` cho môi trường thử. Đặt `VITE_UI_PREVIEW` về `0` và build lại để tắt bản mẫu.

- Trong **Tra cứu văn bản**, chọn 01/QĐ-MẪU và so sánh 30/06/2025 với 01/07/2025. **Xem trích dẫn mẫu** mở một hội thoại minh họa riêng. Nguồn thật chưa kết nối.
- Thao tác đổi tên, xuất, xóa lịch sử, báo sai, sửa thông tin công tác, xưng hô và xóa bộ nhớ chỉ cho xem trước. Đăng nhập, gửi câu hỏi, đổi mật khẩu và đăng xuất vẫn dùng API thật. Nút Dừng bị vô hiệu hóa cho đến Ticket 04.

## Kiểm thử ticket 01

Cần Docker, uv với Python 3.12, Node.js 24 và npm. Các lệnh sau chạy từ gốc repo.

```powershell
uv sync --frozen --python 3.12
uv run pytest
uv run ruff check src tests
uv run mypy src tests
npm --prefix client ci
uv run python src/export_openapi.py
npm --prefix client run generate
npm --prefix client run build
$env:PLAYWRIGHT_SKIP_BROWSER_GC = '1'
npm --prefix client exec -- playwright install chromium --only-shell
powershell -NoProfile -ExecutionPolicy Bypass -File .\deploy\test-web.ps1
```

Pytest dùng PostgreSQL testcontainers. Playwright dùng Compose riêng ở cổng 9443, cấp tài khoản mới theo từng ca từ ADMIN tạm, hủy môi trường thử sau khi chạy. Ảnh nằm trong `client/test-results/`. Build Docker tự sinh SDK và schema từ OpenAPI của FastAPI, bao gồm giới hạn độ dài mật khẩu. Khi sửa API và kiểm tra Web ngoài Docker, chạy lại hai lệnh xuất hợp đồng và sinh SDK trước khi build.

Ca `uv run pytest -k integration_security_events` đối soát riêng đầu ra audit của các yêu cầu HTTP theo `X-Request-ID`. Chỉ tài khoản chủ PostgreSQL trong testcontainers đọc nhật ký thử. Kiểm tra này chạy cùng bộ hồi quy, không cần thêm API xem audit vào sản phẩm.

## Kiểm thử ticket 02

Các lệnh kiểm thử ở mục trên chạy cả hai ticket. Chạy riêng API hỏi đáp bằng `uv run pytest -q tests/api/test_conversations.py`. Bộ thử dựng image API từ Dockerfile, gắn adapter trong `tests/fakes` vào container thử, dùng Caddy và PostgreSQL testcontainers trên mạng riêng. Kịch bản chậm kiểm tra heartbeat, thứ tự trong hội thoại và việc lưu sau khi đóng kết nối. Các ca lỗi chủ động chặn ghi trên PostgreSQL thử. Không cần tải mô hình.

[Kiểm thử Web](client/tests/chat.spec.ts) dùng cùng môi trường Playwright với Ticket 01. Riêng `test-web.ps1` cấp 600 yêu cầu/IP mỗi 60 giây vì bốn bộ kiểm thử 01, 02, 51 và 52 dùng chung loopback. Hạn mức mặc định khi chạy Web vẫn là 120. [Ảnh nghiệm thu](.scratch/ctu-ai-assistant-mvp/evidence/02/) dùng tài khoản thử. Hợp đồng hiện có ở `/openapi.json`, các tuyến hỏi đáp có tiền tố `/api/v1` và yêu cầu phiên đã đồng ý xử lý dữ liệu.

1. `POST /conversations` với `{}` tạo hội thoại. `GET /conversations` liệt kê hội thoại của mình.
2. `POST /conversations/{conversation_id}/messages` với `{"question":"Trợ lý làm được gì?"}` và header `Idempotency-Key` trả `202` cùng `run_id`.
3. `GET /runs/{run_id}/events` đọc SSE có Bearer token. Chỉ nối thêm `answer.delta` đã kiểm tra. `error` mang Problem Details. `GET /runs/{run_id}` trả trạng thái và số đo phía API.
4. `GET /conversations/{conversation_id}/messages` đọc kết quả đã lưu sau khi mở lại hoặc hết thời gian giữ luồng.

## Nhận diện Web

Logo dùng [PNG gốc của Đại học Cần Thơ](https://www.ctu.edu.vn/images/branding/logo/CTU_logo.png). Màu xanh lấy từ [bộ nhận diện CTU](https://www.ctu.edu.vn/branding). Tranh nền minh họa lấy cảm hứng từ khuôn viên và cầu Cần Thơ. Font Be Vietnam Pro đóng gói nội bộ. [Design token](client/src/app/tokens.css) dùng chung cho giao diện React trên Web và WebView Android sau này.

## Quy ước trạng thái quyết định

Mọi yêu cầu, phương án và quyết định trong tài liệu được gắn một trong các nhãn:

| Nhãn | Ý nghĩa |
|---|---|
| `CONFIRMED` | Yêu cầu hoặc quyết định đã được tác giả luận văn xác nhận. |
| `PROPOSED` | Phương án được đề xuất, chưa phải quyết định chính thức. |
| `TBD` | Vấn đề chưa xác định, được theo dõi trong [OPEN_QUESTIONS.md](docs/OPEN_QUESTIONS.md). |
| `EXPERIMENTAL` | Giải pháp cần nghiên cứu và thực nghiệm trước khi quyết định. |
| `DEFERRED` | Hoãn sang một phiên riêng. Chưa chốt trong phiên thiết kế hệ thống hiện tại. |

Phương án `PROPOSED` chỉ trở thành quyết định khi được tác giả xác nhận. Quyết định kiến trúc quan trọng được ghi thành ADR trong `docs/adr/`.

Nội dung trích từ nguồn tham khảo được ghi nguồn. Các đoạn bắt đầu bằng **Nhận định:** là đánh giá của người viết tài liệu, không phải nội dung của nguồn.

## Phương pháp phát triển

Tác giả luận văn là người trực tiếp trả lời câu hỏi, xác nhận yêu cầu và quyết định thiết kế hệ thống.

1. **Thiết kế sơ bộ.** AI nghiên cứu và đề xuất bộ tài liệu trong `docs/`. Phương án chưa được tác giả xác nhận giữ nhãn `PROPOSED` hoặc `TBD`.
2. **Phân tích chi tiết theo từng chủ đề:** dùng Matt Pocock Skills, chủ yếu là phiên grill-me, lần lượt theo thứ tự ở [ROADMAP.md §1](docs/ROADMAP.md#1-thứ-tự-phân-tích-chi-tiết), đầu vào là [OPEN_QUESTIONS.md](docs/OPEN_QUESTIONS.md). Trong mỗi phiên:
   - Đọc tài liệu hiện có và tài liệu liên quan trước khi đặt câu hỏi; tự nghiên cứu các vấn đề kỹ thuật chưa rõ thay vì hỏi tác giả.
   - Hỏi **từng câu một**; mỗi câu nêu các phương án, ưu nhược điểm và lựa chọn đề xuất.
   - Phản biện quyết định của tác giả nếu phát hiện vấn đề; không hỏi lại nội dung đã `CONFIRMED`.
   - Sau mỗi quyết định được thống nhất: cập nhật tài liệu, xử lý ảnh hưởng tới các thành phần khác, đổi nhãn sang `CONFIRMED`, đánh dấu câu hỏi đã xử lý trong OPEN_QUESTIONS, ghi ADR nếu là quyết định kiến trúc quan trọng.
3. **Lập issue và triển khai:** chỉ bắt đầu sau khi các chủ đề liên quan đã được phân tích chi tiết; issue và spec lưu trong `.scratch/`.

## Bản đồ tài liệu

| Chủ đề | Tài liệu chính |
|---|---|
| Thuật ngữ miền nghiệp vụ | [GLOSSARY.md](GLOSSARY.md) |
| Tổng quan, mục tiêu, ý tưởng tham khảo | [docs/PROJECT_OVERVIEW.md](docs/PROJECT_OVERVIEW.md) |
| Phạm vi và ranh giới | [docs/SCOPE.md](docs/SCOPE.md) |
| Yêu cầu chức năng và phi chức năng | [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) |
| Vai trò, phân quyền, user journey, màn hình | [docs/FUNCTIONAL_DESIGN.md](docs/FUNCTIONAL_DESIGN.md) |
| Kiến trúc tổng thể | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| Cấu trúc codebase MVP, seam kiểm thử và bàn giao cho to-tickets | [docs/CODEBASE_DESIGN.md](docs/CODEBASE_DESIGN.md) |
| Nghiên cứu công nghệ | [docs/TECH_STACK.md](docs/TECH_STACK.md) |
| Cơ sở dữ liệu (PostgreSQL, File Storage) | [docs/DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md) |
| Knowledge Graph pháp lý theo thời gian | [docs/KNOWLEDGE_GRAPH.md](docs/KNOWLEDGE_GRAPH.md) |
| Knowledge Graph Builder và Graph Release | [docs/KG_BUILDER.md](docs/KG_BUILDER.md) |
| Luồng hỏi đáp AI (LangGraph, retrieval, kiểm chứng) | [docs/AI_PIPELINE.md](docs/AI_PIPELINE.md) |
| Phục vụ mô hình local | [docs/MODEL_SERVING.md](docs/MODEL_SERVING.md) |
| Bộ nhớ hội thoại | [docs/MEMORY.md](docs/MEMORY.md) |
| Ranh giới và hợp đồng API | [docs/API_DESIGN.md](docs/API_DESIGN.md) |
| Bảo mật | [docs/SECURITY.md](docs/SECURITY.md) |
| Hiệu năng | [docs/PERFORMANCE.md](docs/PERFORMANCE.md) |
| Phương pháp nghiên cứu và đánh giá | [docs/EVALUATION.md](docs/EVALUATION.md) |
| Triển khai và vận hành | [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) |
| Lộ trình | [docs/ROADMAP.md](docs/ROADMAP.md) |
| Câu hỏi mở | [docs/OPEN_QUESTIONS.md](docs/OPEN_QUESTIONS.md) |
| Danh mục nguồn tham khảo | [docs/REFERENCES.md](docs/REFERENCES.md) |

Quy ước làm việc cho agent: [AGENTS.md](AGENTS.md). Issue và spec: thư mục `.scratch/` theo [docs/agents/issue-tracker.md](docs/agents/issue-tracker.md). Quyết định kiến trúc đã xác nhận: `docs/adr/`.
