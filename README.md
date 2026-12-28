# CTU AI Assistant

Trợ lý AI hỏi đáp văn bản pháp luật, quy định, quy chế và quy trình nghiệp vụ dành cho cán bộ, giảng viên Trường Đại học Cần Thơ (CTU). Hệ thống được định hướng xây dựng trên **Agentic Knowledge Graph** kết hợp **mô hình ngôn ngữ lớn chạy cục bộ (local LLM)**. API model chỉ dùng để test luồng với bộ dữ liệu thử nghiệm riêng được phép gửi ra ngoài.

> Hệ thống chỉ hỗ trợ tra cứu và giải đáp. Hệ thống không thay thế thẩm quyền quyết định chính thức của phòng pháp chế hoặc của người có thẩm quyền.

## Trạng thái dự án

- Dự án có [55 ticket MVP](.scratch/ctu-ai-assistant-mvp/README.md). 01, 02 và 51–55 đã merge. [UI First](.scratch/ctu-ai-assistant-mvp/reviews/ui-first-final-acceptance.md) đã đóng qua PR #9. Ticket 04 thuộc giai đoạn Backend và tích hợp theo DAG.
- [Ticket 01](.scratch/ctu-ai-assistant-mvp/issues/01-dang-nhap-web.md) cung cấp đăng nhập Web, hồ sơ, đồng ý xử lý dữ liệu, đổi mật khẩu và đăng xuất. Tác giả chấp nhận phải đăng nhập lại nếu F5 làm mất phản hồi xoay cookie. [Follow-up 01](.scratch/ctu-ai-assistant-mvp/issues/01-dang-nhap-web.md#refresh-f5) đã được đánh giá ở 29. Giữ từ chối cookie đã dùng, kể cả khi phản hồi bị mất.
- [Ticket 02](.scratch/ctu-ai-assistant-mvp/issues/02-hoi-dap-dau-tien.md) cung cấp hỏi đáp Web qua REST và SSE, lưu hội thoại riêng trong PostgreSQL. P1 chưa kết nối nguồn văn bản.
- 51–55 dùng chung khung điều hướng cho USER, LEGAL_OFFICER và ADMIN trên Web, cùng giao diện cá nhân trên Mobile. [UI Acceptance](.scratch/ctu-ai-assistant-mvp/reviews/ui-first-final-acceptance.md) trên bản nghiệm thu đạt 30/30 tiêu chí và 28/28 nhóm sau khi sửa UUID cũ trong lịch sử và tên hai nút hồ sơ của 51. **Functional Acceptance của phần chưa tích hợp vẫn DEFERRED.**
- [Ticket 30](.scratch/ctu-ai-assistant-mvp/evidence/30/README.md) đóng gói React bằng Capacitor, cấu hình máy chủ HTTPS trực tiếp trong APK và dùng [phiên Android](docs/adr/0007-phien-android.md). Nghiệm thu đồng bộ hai chiều thuộc 39.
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

## Tài khoản và phiên ở Ticket 29

Ở bản thường, ADMIN mở **Quản trị** để tìm theo email, lọc vai trò, trạng thái và cấp tài khoản. Chỉ cấp USER hoặc LEGAL_OFFICER. Có thể thêm đơn vị dùng cho tài khoản khi cấp hoặc cập nhật công tác. Đổi vai trò hoặc khóa sẽ kết thúc mọi phiên của người đó. Mở khóa cần đăng nhập lại. Chế độ USER chỉ đổi giao diện.

Mở **Tài khoản** để chọn đơn vị, sửa chức danh và cách xưng hô. Email, quyền và trạng thái không được sửa qua hồ sơ. Các form minh họa trong bản xem trước vẫn tách riêng.

Khi nâng cấp, chạy lại `deploy/start.ps1` với đúng volume và thư mục bí mật. Giữ cả `.secrets/message_key` và `.secrets/session_key`. Script tạo bí mật thứ hai nếu chưa có. Thay bí mật này làm mất khả năng đọc trạng thái trình duyệt cũ. Xem [ADR-0006](docs/adr/0006-khoi-phuc-phien-web.md).

## Nhật ký thao tác ở Ticket 38

ADMIN mở **Quản trị → Audit Log** trên Web. Tra cứu theo UUID người thực hiện, đối tượng, hành động, kết quả, ngày hoặc mã yêu cầu. Nhập `anonymous` cho lần đăng nhập chưa xác thực. Hai ngày đều tính theo giờ Việt Nam, kể cả ngày kết thúc. Mở từng dòng để đọc chi tiết. Tải lại trang sẽ đọc trang đầu, không lưu bộ lọc và dữ liệu audit vào lịch sử trình duyệt.

Bản thường dùng [API tra cứu](docs/API_DESIGN.md#nhật-ký-thao-tác-ở-ticket-38). Migration 005 chạy cùng bootstrap, không sửa dữ liệu cũ. Bản xem trước 54 vẫn dùng mẫu riêng. [Cách kiểm và bằng chứng](.scratch/ctu-ai-assistant-mvp/evidence/38/README.md).

<a id="hỏi-đáp-web-ở-ticket-02"></a>

## Hỏi đáp Web ở Ticket 02 và 04

Sau khi chạy lệnh trên, đăng nhập và đồng ý xử lý dữ liệu để mở chat. Chọn một câu gợi ý hoặc nhập câu hỏi. Nhấn Enter để gửi, Shift + Enter để xuống dòng. Mở hồ sơ ở góc trên bên phải hoặc chọn Tài khoản để đổi mật khẩu hoặc đăng xuất. Trên điện thoại, mở danh sách hội thoại bằng nút ở góc trên bên trái.

- Thử “Trợ lý làm được gì?” để nhận giới thiệu (`ANSWERED`), “Tôi được nghỉ phép bao nhiêu ngày?” để kiểm tra khi nguồn chưa sẵn sàng (`UNAVAILABLE`) và “Hôm nay thời tiết thế nào?” để xem từ chối ngoài phạm vi (`ABSTAINED`, `out_of_scope`).
- LangGraph chạy trong API, dùng quy tắc tiếng Việt và mẫu cố định đã kiểm tra. Bộ nhận diện còn giới hạn, câu chưa nhận diện được chuyển sang nhánh cần nguồn. Chưa có tra cứu pháp lý, Graph Release hay LLM thật. `release_id` để trống theo phương án PROPOSED. Chỉ kiểm thử mới lắp adapter giả vào `ChatModelPort`.
- [Ticket 04](.scratch/ctu-ai-assistant-mvp/issues/04-noi-lai-va-huy.md) nối lại SSE sau mốc đã đọc. Chọn **Dừng** để hủy lượt đang chờ hoặc đang chạy. Đóng tab vẫn để máy chủ xử lý.
- Mất 201 hoặc 202 thì chọn **Tải lại hội thoại** để đối soát. Nếu chưa chắc chắn, thử đọc lại. Không tự gửi lại. Khi biết hội thoại, gửi lại thủ công cùng câu chưa xác nhận trong phiên này dùng lại khóa. F5 trong cùng lần đăng nhập cho phép nhận lại khóa giải mã sau xác thực. Nếu không ghi được bản mã đối soát vào IndexedDB thì Web báo chưa gửi. Kiểm tra kết nối và quyền lưu, sau đó nhấn Gửi. Vẫn có thể đọc lịch sử khi đủ quyền.
- Nội dung tin nhắn được mã hóa ở tầng ứng dụng. Giữ riêng khóa `.secrets/message_key` do script tạo và bảo quản cùng thông tin khôi phục môi trường. Mất hoặc thay khóa sẽ khiến lịch sử cũ không thể giải mã.
- Khi thử lại POST hỏi đáp sau 401, Web giữ khóa xoay phiên và giới hạn lần thử đó ở 10 giây để tab khác có thể tiếp tục. Hết hạn không chứng minh giao dịch thất bại. Nếu chưa biết kết quả tạo hoặc gửi, dùng GET đối soát. Mốc này độc lập với hạn chờ hàng đợi.
- Cấu hình thử nghiệm PROPOSED gồm 2.000 ký tự mỗi câu, một worker API, `SSE_HEARTBEAT_SECONDS` mặc định 5 giây im lặng, `SSE_KEEP_SECONDS` mặc định 30 giây giữ sự kiện tạm sau khi kết thúc, `MODEL_TIMEOUT_SECONDS` mặc định 30 giây và `APP_TIMEZONE` mặc định `Asia/Ho_Chi_Minh`. Không lưu bản ghi SSE lâu dài và không giữ heartbeat trong bộ đệm phát lại. Tiến trình có thể trôi qua rất nhanh khi dùng mẫu cố định.

## Giao diện USER trên Web

[Ticket 52](.scratch/ctu-ai-assistant-mvp/issues/52-ui-user.md) dùng lại Hỏi đáp, Lịch sử và Tài khoản của 01–02 trong khung 51. Dưới câu trả lời, chọn biểu tượng tiến trình để xem các bước SSE đã nhận trong phiên. Khi mở bản lưu, chọn biểu tượng lịch để xem ngày xét.

[Ticket 22](.scratch/ctu-ai-assistant-mvp/issues/22-lich-su-va-xuat-hoi-thoai.md) nối **Lịch sử** với API. Tìm theo tiêu đề trên toàn bộ hội thoại của mình, đổi tên hoặc tải JSON từng hội thoại tại dòng tương ứng. Trong **Tài khoản**, chọn **Xem lịch sử hội thoại** hoặc **Xuất toàn bộ lịch sử**. Tệp JSON chứa nội dung riêng tư ở dạng đọc được. Khi mở lại, câu trả lời giữ trích dẫn gốc và có cảnh báo nếu Graph Release hiện hành khác bản đã dùng. [Hợp đồng phân trang và xuất](docs/API_DESIGN.md#lịch-sử-hội-thoại-ticket-22).

**Xem trước khi phát triển.** Vite dev và `deploy/test-web.ps1` bật sẵn bản mẫu. Dùng `deploy/test-web.ps1` để kiểm thử trên project Compose riêng. Giữ mặc định `VITE_UI_PREVIEW=0` khi chạy thật.

### Xem trước Web và Mobile

Mở PowerShell riêng ở gốc repo để tách project Compose, volume, bí mật và cổng khỏi bản chạy thường.

```powershell
$env:COMPOSE_PROJECT_NAME = 'ctu-ui-preview'
$env:CTU_SECRET_DIR = '../.secrets/preview'
$env:CTU_PORT = '9444'
$env:VITE_UI_PREVIEW = '1'
powershell -NoProfile -ExecutionPolicy Bypass -File .\deploy\start.ps1
```

Dùng hồ sơ trình duyệt thử riêng và tài khoản ADMIN thử. Với cài đặt mới, email mặc định là `admin@example.org` và mật khẩu khởi tạo nằm ở `.secrets/preview/admin_password`. Đăng nhập, đồng ý xử lý dữ liệu rồi chọn kênh.

- [Web](https://localhost:9444/) giữ menu theo vai trò cả khi cửa sổ hẹp. ADMIN mở **Pháp chế** hoặc **Quản trị** để xem mẫu, chọn **Chuyển sang chế độ USER** để thử điều hướng cá nhân. Quyền API giữ nguyên.
- [Mobile](https://localhost:9444/?channel=mobile) chỉ hiện bốn mục cá nhân cho cả ba vai trò. Bật mô phỏng cảm ứng ở 320×640, 390×844 hoặc 844×390. Đây là React chạy trong trình duyệt. Cấu hình máy chủ, phiên native và APK thuộc 30, liên thông hai kênh thuộc 39.
- Dừng bằng `docker compose -f deploy/compose.yaml down` trong cửa sổ PowerShell đó rồi đóng cửa sổ. Bản chạy thường dùng cổng 8443 và build mặc định `VITE_UI_PREVIEW=0`. Tham số URL không bật được fixture trong bản này.

- Trong **Tra cứu văn bản**, chọn 01/QĐ-MẪU và so sánh 30/06/2025 với 01/07/2025. **Xem trích dẫn mẫu** mở một hội thoại minh họa riêng. Nguồn thật chưa kết nối.
- Các thao tác trong khung **Dữ liệu mẫu** chỉ cho xem trước. Đăng nhập, gửi câu hỏi, đổi mật khẩu, đăng xuất, đổi tên và xuất hội thoại ngoài khung mẫu dùng API thật. Nút Dừng khả dụng khi xác định được lượt đang xử lý.

## Kiểm thử ticket 01

Cần Docker, uv với Python 3.12, Node.js 24 và npm. Các lệnh sau chạy từ gốc repo trong PowerShell mới, bao gồm hồi quy 01–02 và 51–55.

```powershell
uv sync --frozen --python 3.12
uv run pytest
uv run ruff check src tests
uv run ruff format --check src tests
uv run mypy src tests
npm --prefix client ci
npm --prefix client run lint
uv run python src/export_openapi.py
npm --prefix client run generate
node --test client/tests/navigation.unit.ts client/tests/sessionViews.test.ts client/tests/mobile.unit.ts
npm --prefix client run build
npm --prefix client audit
uv export --locked --no-emit-project --quiet -o .venv/requirements.txt
uvx pip-audit==2.10.1 --strict --disable-pip --require-hashes -r .venv/requirements.txt
$env:PLAYWRIGHT_SKIP_BROWSER_GC = '1'
npm --prefix client exec -- playwright install chromium --only-shell
powershell -NoProfile -ExecutionPolicy Bypass -File .\deploy\test-web.ps1
```

Pytest dùng PostgreSQL testcontainers. Playwright dùng Compose riêng ở cổng 9443, cấp tài khoản mới theo từng ca từ ADMIN tạm, hủy môi trường thử sau khi chạy. Ảnh nằm trong `client/test-results/`. Build Docker tự sinh SDK và schema từ OpenAPI của FastAPI, bao gồm giới hạn độ dài mật khẩu. Khi sửa API và kiểm tra Web ngoài Docker, chạy lại hai lệnh xuất hợp đồng và sinh SDK trước khi build.

[CI lượt hỏi](.github/workflows/ci.yml) chạy khi mở, mở lại hoặc cập nhật pull request và khi push vào `master`. Commit mới hủy lượt cũ của cùng PR hoặc cùng nhánh `master`. `quality` kiểm mã, sinh lại SDK, build Web và chạy test Node. `audit` kiểm hai lockfile. [Dependabot](.github/dependabot.yml) kiểm phiên bản hằng tuần. Playwright chạy riêng trên Compose thử. Không cần GPU, model thật hay dữ liệu người dùng.

`integration` chạy toàn bộ pytest trên ba runner độc lập. `builder` chạy `tests/builder`, `api-heavy` chạy ba module API tốn thời gian, `remaining` tự thu nhận các ca còn lại, gồm HTTP/SSE và [kiểm import, build và quét các lớp image production](tests/ci/). Mỗi nhóm có 30 phút và vẫn chạy khi nhóm khác lỗi. Cả ba phải đạt. Khi đổi tên hoặc di chuyển module trong danh sách `heavy_api`, cập nhật danh sách đó trong workflow.

Chạy nhanh `uv run --locked pytest -q tests/ci` nếu chỉ sửa ranh giới hoặc đóng gói. Khi thêm image chạy thật, thêm target vào `test_production_image`. Các ca mới dưới `tests/` được pytest thu nhận theo quy ước đặt tên. Dùng testcontainers khi cần kho thật và `tmp_path` cho File Storage tạm. Xem [bằng chứng và giới hạn của 05](.scratch/ctu-ai-assistant-mvp/evidence/05/results.md).

Chạy `uv run --locked pytest -k "audit or integration_security_events"` để đối chiếu `X-Request-ID` qua REST, PostgreSQL và log kỹ thuật. Bộ kiểm dùng DB thử và có ca ép lỗi khi commit.

## Kiểm thử ticket 02 và 04

Bootstrap áp dụng cả `migrations/003_run_lifecycle.sql`. Dùng một worker API trên một cơ sở dữ liệu. Khi khởi động, API đánh dấu lượt còn chạy là `interrupted`, không tự suy luận lại. Cấu hình Compose gồm `RUN_CONCURRENCY=1`, `RUN_QUEUE_SIZE=4`, `RUN_QUEUE_SECONDS=30` và `SSE_KEEP_SECONDS=30`. Đây là mặc định demo. Khi đầy hoặc quá hạn, kiểm 202 và thông báo bận trong bản lưu. 429 dành cho giới hạn yêu cầu.

Trong Compose thử, `deploy/test-web.ps1` gắn riêng `tests/fakes/compose.yaml` để thay ChatModelPort. Dùng “Chào trợ lý” để thử Dừng và “Chào bạn” để thử nối lại. Không áp dụng tệp này cho production. Để kiểm bản production trên project Compose thử mới ở cổng 9443, giữ các biến cô lập của script, đặt `VITE_UI_PREVIEW=0` và `IP_LIMIT=120`. Dùng `deploy/start.ps1` không kèm override, rồi chạy `npm --prefix client test -- shell.spec.ts production04.spec.ts`. Chỉ dùng tài khoản và dữ liệu thử.

Chạy riêng API hỏi đáp bằng `uv run pytest -q tests/api/test_conversations.py`. Bộ thử dựng image API từ Dockerfile, gắn adapter trong `tests/fakes` vào container thử, dùng Caddy và PostgreSQL testcontainers trên mạng riêng. Kịch bản chậm kiểm tra heartbeat, thứ tự trong hội thoại và việc lưu sau khi đóng kết nối. Các ca lỗi chủ động chặn ghi trên PostgreSQL thử. Không cần tải mô hình.

[Kiểm thử Web](client/tests/chat.spec.ts) dùng cùng môi trường Playwright với Ticket 01. Riêng `test-web.ps1` cấp 600 yêu cầu/IP mỗi 60 giây vì các bộ kiểm thử 01, 02, 04 và 51–55 dùng chung loopback. Hạn mức mặc định khi chạy Web vẫn là 120. [Ảnh nghiệm thu](.scratch/ctu-ai-assistant-mvp/evidence/02/) dùng tài khoản thử. Hợp đồng hiện có ở `/openapi.json`, các tuyến hỏi đáp có tiền tố `/api/v1` và yêu cầu phiên đã đồng ý xử lý dữ liệu.

1. `POST /conversations` với `{}` và header `Idempotency-Key` riêng trả 201. `GET /conversations` liệt kê hội thoại của mình.
2. `POST /conversations/{conversation_id}/messages` với `{"question":"Trợ lý làm được gì?"}` và header `Idempotency-Key` trả `202` cùng `run_id`.
3. `GET /runs/{run_id}/events` đọc SSE có Bearer token. Chỉ nối thêm `answer.delta` đã kiểm tra. `error` mang Problem Details. `GET /runs/{run_id}` trả trạng thái và số đo phía API.
4. `GET /conversations/{conversation_id}/messages` đọc kết quả đã lưu sau khi mở lại hoặc hết thời gian giữ luồng (410).
5. `GET /requests/reconcile` đối soát theo khóa, thao tác và đích qua header theo [hợp đồng](docs/API_DESIGN.md#42-vòng-đời-một-lượt-hỏi). `POST /runs/{run_id}/cancel` trả trạng thái đã ghi.

## Nhận diện Web

Logo dùng [PNG gốc của Đại học Cần Thơ](https://www.ctu.edu.vn/images/branding/logo/CTU_logo.png). Màu xanh lấy từ [bộ nhận diện CTU](https://www.ctu.edu.vn/branding). Tranh nền minh họa lấy cảm hứng từ khuôn viên và cầu Cần Thơ. Font Be Vietnam Pro đóng gói nội bộ. [Design token](client/src/app/tokens.css) dùng chung cho giao diện React trên Web và WebView Android.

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
