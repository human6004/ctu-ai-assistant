# Vận hành và kiểm thử

## Khởi động và nâng cấp

Làm theo [hướng dẫn chạy Web](../README.md#chạy-web-trên-windows) từ gốc repo. [Script khởi động](../deploy/start.ps1) tạo các bí mật còn thiếu và gọi Compose. Compose chỉ công bố cổng HTTPS của [Caddy](../deploy/Caddyfile) trên `127.0.0.1` với tên `localhost`. Script không cài CA vào Windows. Để đối chiếu chứng chỉ, xuất riêng chứng chỉ gốc công khai của project đang chạy.

```powershell
docker compose -f deploy/compose.yaml cp proxy:/data/caddy/pki/authorities/local/root.crt .secrets/ctu-local.crt
```

Chỉ tin cậy CA sau khi xác minh đúng môi trường. Không chia sẻ khóa riêng. Khi nâng cấp, sao lưu trước rồi chạy lại `deploy/start.ps1` với đúng project, volume và thư mục bí mật. Các worktree dùng cùng tên project mặc định `ctu-ai-assistant`. Muốn cài độc lập, đặt riêng tên project, cổng và thư mục bí mật trước lần chạy đầu.

- Giữ `pg_password` và `api_password` khớp cơ sở dữ liệu. `admin_password` chỉ dùng khi tạo ADMIN đầu tiên. Không đưa `.secrets/` vào Git.
- Mất `message_key` làm mất khả năng giải mã dữ liệu cũ, gồm tin nhắn và checkpoint. Mất `session_key` làm mất khả năng đọc trạng thái Web đã mã hóa. Không để script tạo khóa khác cho một kho dữ liệu cũ.
- Giữ cả ba volume `pgdata`, `deletions` và `certs`. Khi dừng, không dùng `--volumes` vì tùy chọn này xóa cả dữ liệu của project. Nếu khởi động lỗi, xem `docker compose -f deploy/compose.yaml ps -a` và kiểm tra `setup` trước API. `setup` phải kết thúc thành công.

## Cấu hình hiện tại

Đặt biến trong PowerShell trước khi chạy script. Giá trị dưới đây lấy từ [Compose](../deploy/compose.yaml). Thời gian tính bằng giây.

| Biến | Mặc định và ý nghĩa |
| --- | --- |
| `CTU_PORT`, `CTU_SECRET_DIR`, `ADMIN_EMAIL` | `8443`, `../.secrets` tính từ `deploy/`, `admin@example.org` |
| `IP_LIMIT`, `ACCOUNT_LIMIT`, `WINDOW_SECONDS` | 120 yêu cầu mỗi IP và 60 mỗi tài khoản trong 60 giây. Đăng xuất vẫn kiểm IP và CSRF trên Web. |
| `FAILED_LIMIT`, `LOCK_SECONDS` | 5 lần sai mật khẩu trong 300 giây sẽ khóa tạm 300 giây tính từ lần sai thứ năm. |
| `RUN_CONCURRENCY`, `RUN_QUEUE_SIZE`, `RUN_QUEUE_SECONDS` | 1 lượt đang xử lý, 4 lượt chờ, chờ tối đa 30 giây. Một câu hỏi tối đa 2.000 ký tự. |
| `SSE_HEARTBEAT_SECONDS`, `SSE_KEEP_SECONDS` | Gửi tín hiệu sau 5 giây im lặng, giữ tạm sự kiện 30 giây sau khi kết thúc. |
| `MODEL_TIMEOUT_SECONDS`, `CLARIFY_TIMEOUT_SECONDS`, `APP_TIMEZONE` | Chờ model 30 giây, chờ bổ sung dữ kiện 300 giây, múi giờ `Asia/Ho_Chi_Minh`. |

## Phiên, quyền và dữ liệu riêng

- [Backend](../src/ctu_assistant/backend/identity.py) kiểm phiên, đồng ý xử lý dữ liệu, chủ sở hữu và quyền. Mật khẩu mới dài 15–256 ký tự. Access token có hạn 10 phút, refresh token 7 ngày và được xoay khi làm mới. Đăng xuất kết thúc phiên hiện tại. Đổi mật khẩu, đổi vai trò hoặc khóa tài khoản sẽ thu hồi mọi phiên của tài khoản đó.
- Web dùng cookie refresh `HttpOnly`, `Secure`, `SameSite=Strict` và kiểm nguồn yêu cầu. [IndexedDB](../client/src/transport/sessionVault.ts) giữ biên nhận chống trùng đã mã hóa theo phiên. Khóa giải mã chỉ ở RAM. Nếu lưu biên nhận thất bại, sửa quyền lưu trước khi gửi. Mất phản hồi xoay cookie có thể buộc đăng nhập lại.
- [Plugin Android](../client/android/app/src/main/java/vn/edu/ctu/assistant/) giữ refresh token ở native, mã hóa bằng khóa trong Android Keystore và gắn với máy chủ. Không chuyển refresh token cho JavaScript. Đăng xuất trước khi đổi máy chủ.
- Chỉ chủ tài khoản được đọc, đổi tên và xuất hội thoại của mình. Xóa mục nhớ không xóa hội thoại gốc. Quyền pháp chế hay ADMIN không cho phép đọc hội thoại riêng của người khác. Hồ sơ tự khai hỗ trợ xét điều kiện, không cấp quyền. Quyền duyệt và đổi bản nằm trong [quy trình phát hành](KNOWLEDGE_GRAPH.md#dựng-và-phát-hành-an-toàn).
- Dùng `X-Request-ID` để tra sự cố. ADMIN có thể lọc **Audit Log** theo mã yêu cầu, người thao tác, đối tượng, hành động, kết quả và ngày Việt Nam. Không ghi token, câu hỏi, prompt hay nội dung riêng vào log kỹ thuật. Không dùng hội thoại thật để huấn luyện hoặc làm dữ liệu thử. Khi tích hợp phản hồi, cho người gửi xem và đồng ý chia sẻ đúng lượt được chọn.

## Model và kho tri thức

**Cần xử lý khi nối Local LLM.** [API hiện tại](../src/ctu_assistant/api.py) truyền bộ nhớ theo tài khoản cho AI khi adapter khai báo `is_local=True`. AI có thể đọc mục nhớ khi bắt đầu và tự ghi thêm sau lượt hỏi. Tách hai hành vi đó khỏi việc chọn model trước khi dùng dữ liệu thật. Giữ xem, xóa và chống ghi lại sau xóa. Hiện chưa có biến Compose để tắt riêng tính năng này.

- Chỉ chạy LLM và embedding trên máy hoặc máy chủ nội bộ do đơn vị vận hành. Không gửi dữ liệu sang API AI bên ngoài, kể cả khi model lỗi. Màn hình [cấu hình model mẫu](../client/src/admin/Models.tsx) còn nhắc phương án cũ. Không dùng màn hình này để cấu hình hệ thống.
- Khi tích hợp, kiểm nguồn, giấy phép, checksum và phiên bản model. Giới hạn kết nối ra ngoài và thời gian chờ. Thử tiếng Việt trên máy đích trước khi chọn model. Đổi `model_id`, `dimension` hay `normalization` của embedding cần dựng lại chỉ mục tương ứng và kiểm cả truy vấn lẫn bản dựng.
- Tiến trình API có thể đọc `CTU_BLUE_URI`, `CTU_BLUE_PASSWORD`, `CTU_GREEN_URI`, `CTU_GREEN_PASSWORD`. Compose hiện chưa truyền các biến này. Còn cần đăng ký đích, snapshot, cấu hình dựng, cấp kho tệp và kết nối worker với quyền tối thiểu. Vai trò `ctu_builder` được [tạo với NOLOGIN](../migrations/006_build_jobs.sql).
- Đổi bản hiện phụ thuộc `CTU_GRAPH_CONTROL` và [script kiểm đích](../src/ctu_assistant/graph/control.py). Script hiện cần Docker CLI cùng `CTU_BLUE_CONTAINER` và `CTU_GREEN_CONTAINER`. Thiếu bộ điều khiển có thể trả `503`. Khi tích hợp, tách vận hành container khỏi API, giữ kiểm ID và hash. Không cấp Docker socket cho API. Nếu đích bận hoặc sai bản, giữ bản đang chạy và kiểm tra lượt còn ghim trước khi thử lại.

## Khi gián đoạn hỏi đáp

Các đường dẫn sau có tiền tố `/api/v1`. SDK được sinh từ [OpenAPI của FastAPI](../src/export_openapi.py). Tạo hội thoại bằng `POST /conversations`, gửi câu hỏi bằng `POST /conversations/{conversation_id}/messages`. Mã `202` cho biết máy chủ đã nhận lượt, chưa đảm bảo có câu trả lời.

| Triệu chứng | Xử lý |
| --- | --- |
| Mất phản hồi tạo hội thoại (`201`) hoặc gửi câu (`202`) | Dùng `GET /requests/reconcile` với `Idempotency-Key` cũ và `X-Operation` là `create_conversation` hoặc `send_message`. Chỉ gửi `X-Conversation-ID` khi đối soát câu hỏi. Không tự gửi lại bằng khóa mới. |
| SSE đứt | Nối `GET /runs/{run_id}/events` với Bearer và `Last-Event-ID`. Nếu `410`, đọc `GET /runs/{run_id}` và `GET /conversations/{conversation_id}/messages`. |
| `run.completed` với `CLARIFY` | Luồng SSE đã đóng, lượt vẫn chờ. Chủ hội thoại gửi `clarification_id` và `answer` một lần đến `POST /runs/{run_id}/clarification` trước hạn. Khi nhận `202`, nối lại SSE với `Last-Event-ID` bằng `last_event_id` vừa nhận. |
| Muốn dừng | Gửi `POST /runs/{run_id}/cancel`. Khi đang chờ làm rõ, thêm `?clarification_id={id}` để chỉ hủy đúng yêu cầu đó. Nếu gặp `409` khi hủy hoặc trả lời, đọc lại trạng thái lượt. |
| Quá tải hoặc lỗi nguồn | Với `429`, chờ theo `Retry-After`. Lượt đã nhận `202` vẫn có thể hết hạn chờ. Khi `UNAVAILABLE`, kiểm bản đang phục vụ, kết nối Neo4j, cấu hình embedding và bước kiểm bắt buộc. |

## Sao lưu và phục hồi

**Đã có** nhật ký xóa mục nhớ ở `/var/lib/ctu-deletions/memory.jsonl` trên volume `deletions`, tách khỏi bản sao PostgreSQL. Khi kho đã có `ai.store` mà thiếu nhật ký, bootstrap dừng với lỗi `Thiếu nhật ký xóa bộ nhớ hiện hành.` Không tạo tệp rỗng để bỏ qua lỗi.

**Mục tiêu vận hành chưa tự động hóa.** Sao lưu PostgreSQL bằng `pg_dump -Fc` mỗi ngày, giữ 7 bản mã hóa ngoài volume đang chạy và bảo quản khóa riêng biệt. Giữ snapshot, tệp nguồn, bản trích, cấu hình và hash của các bản còn được hội thoại tham chiếu, kể cả khi đã qua vòng 7 bản. Dựng lại Neo4j từ các nguồn này.

Khi phục hồi, dừng nhận yêu cầu và dừng worker. Phục hồi vào cơ sở dữ liệu cô lập, giữ nhật ký xóa mới nhất và dùng đúng khóa. Chạy [`replay_deletions(dsn, message_key, journal)`](../src/ctu_assistant/ai/long_term.py) trước khi mở truy cập. Hàm chỉ xử lý mục nhớ. Nếu thiếu nhật ký hoặc không xác minh được phạm vi xóa, tiếp tục cách ly. Kiểm dữ liệu đã xóa, quyền, hash nguồn và khả năng dựng lại trước khi cho phép sử dụng.

Chưa có quy trình hoàn chỉnh cho xóa hội thoại cùng checkpoint, dọn theo hạn và phục hồi toàn hệ thống. Mốc thiết kế là 180 ngày từ hoạt động cuối cho hội thoại và checkpoint, 365 ngày từ cập nhật cuối cho mục nhớ, 90 ngày cho vết lượt hỏi và 365 ngày cho audit. Khi triển khai, phải xử lý yêu cầu xóa ngay và ngăn dữ liệu xuất hiện lại sau phục hồi.

## Phát triển và kiểm thử

Cần uv, Python 3.12, Node.js 24 và npm. Các bài tích hợp dùng Docker và Testcontainers. Từ gốc repo, chuẩn bị môi trường và sinh lại SDK trước khi build Web ngoài Docker. Lặp lại hai lệnh sinh hợp đồng và SDK khi đổi API.

```powershell
uv sync --locked --python 3.12
npm --prefix client ci --no-audit
uv run --locked python src/export_openapi.py
npm --prefix client run generate
npm --prefix client run build
```

Chạy `uv run --locked pytest -q tests/rules` để kiểm luật thuần. Thay `tests/rules` bằng `tests/api/test_conversations.py` để kiểm REST/SSE, `tests/builder` để kiểm staging hoặc `tests/ci` để kiểm ranh giới import và image.

[CI](../.github/workflows/ci.yml) chạy trên pull request và khi đẩy vào `master`, gồm Ruff, mypy, lint, sinh SDK, build, Node, ba nhóm pytest và kiểm dependency. Playwright và APK chạy riêng.

### Xem trước và kiểm Web

Mở PowerShell riêng và dùng hồ sơ trình duyệt thử. Các biến sau tách cổng, volume và bí mật. Bản thường dùng `VITE_UI_PREVIEW=0`. Vite dev và script kiểm Web bật dữ liệu mẫu.

```powershell
$env:COMPOSE_PROJECT_NAME = 'ctu-ui-preview'
$env:CTU_SECRET_DIR = '../.secrets/preview'
$env:CTU_PORT = '9444'
$env:VITE_UI_PREVIEW = '1'
powershell -NoProfile -ExecutionPolicy Bypass -File .\deploy\start.ps1
```

Mở [Web](https://localhost:9444/) hoặc [giao diện di động trên trình duyệt](https://localhost:9444/?channel=mobile). Mật khẩu ban đầu ở `.secrets/preview/admin_password`. Đăng nhập và chat vẫn gọi API. Dừng bằng `docker compose -f deploy/compose.yaml down` trong cùng cửa sổ, rồi đóng cửa sổ đó.

Để chạy Playwright, mở PowerShell mới. [Script kiểm Web](../deploy/test-web.ps1) tạo project tạm trên cổng 9443, gắn adapter thử và xóa volume thử sau khi chạy. Không dùng cấu hình thử để xác nhận kết nối AI thật.

```powershell
$env:PLAYWRIGHT_SKIP_BROWSER_GC = '1'
npm --prefix client exec -- playwright install chromium --only-shell
powershell -NoProfile -ExecutionPolicy Bypass -File .\deploy\test-web.ps1
```

### Android

Sau khi sinh SDK, chuẩn bị JDK và Android SDK theo [môi trường đã thử](../.scratch/ctu-ai-assistant-mvp/evidence/30/build.md). Chạy `npm --prefix client run android:sync`, vào `client/android` rồi chạy `.\gradlew.bat :app:assembleDebug`. Bản debug ở `app/build/outputs/apk/debug/app-debug.apk` tính từ thư mục đó.

Nhập địa chỉ HTTPS của máy chủ không kèm đường dẫn. `localhost` trên Android là chính thiết bị. Khi thử qua USB hoặc giả lập cần chuyển tiếp cổng và cấu hình CA đúng cho bản debug. Giữ xác minh TLS. [Kết quả trên giả lập](../.scratch/ctu-ai-assistant-mvp/evidence/30/README.md) ghi rõ phạm vi đã kiểm.
