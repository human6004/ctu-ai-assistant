# 02: Hỏi Trợ lý làm được gì và nhận tiến trình thật trên Web

Status: done

Blocked by: 01

Giai đoạn: P1

User story: 2, 3, 4, 14, 34, 35, 36, 58, 70, 113

**Mục tiêu.** Người đã đăng nhập gửi một câu tiếng Việt về khả năng của Trợ lý, xem tiến trình và đọc lại kết quả đã lưu, kể cả khi chưa có đồ thị.

**Phạm vi.** FR-QA-01, FR-QA-14, ADR-0003/0004. Chỉ lời chào, giới thiệu khả năng và xử lý an toàn khi thiếu nguồn. Giới hạn đầu vào. Backend tạo `user_context` từ phiên, quản lý lịch sử và SSE. AI tối giản bằng LangGraph, không dùng HTTP nội bộ.

**Chủ trì và giao diện.** `conversations` gọi `ai.public.start_run` trong tiến trình, `runtime` dùng `ChatModelPort`. `chat` gửi tin qua REST, đọc SSE có xác thực bằng `fetch`. Tái dùng hỗ trợ SSE sẵn có và kiểu sự kiện OpenAPI, tắt buffering của proxy.

**Seam kiểm thử.** Seam 1. HTTP và SSE thật qua proxy trên PostgreSQL testcontainers. Lắp adapter giả trả kịch bản hợp lệ, lỗi, chậm và nội dung không an toàn. Không thay cả AI, không dựng Graph Release giả.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 52 chat, 51 khung |
| Backend/Domain Owner | 02 hội thoại và run P1 |
| Integration Owner | 02 chat → REST/SSE |
| Acceptance Owner | 02 · S1 + Web, một run, lưu rồi phát |
| Dữ liệu và điều kiện kiểm | Nền · hội thoại thử, cấu hình 02. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [01](01-dang-nhap-web.md).
- Ticket phụ thuộc trực tiếp gồm [03](03-mo-hinh-local.md), [04](04-noi-lai-va-huy.md), [05](05-ci-luot-hoi.md), [10](10-kich-hoat-va-rollback-release.md), [30](30-hoi-dap-tren-apk.md), [51](51-khung-ung-dung-va-dieu-huong.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [51](51-khung-ung-dung-va-dieu-huong.md), [52](52-ui-user.md), [55](55-ui-mobile.md).

Khóa tin nhắn và GET khi đã biết run thuộc luồng nền. 04 bổ sung chống trùng khi tạo và đối soát khi chưa biết ID. 29 mở rộng ngữ cảnh phiên cho 18.

## Tiêu chí nghiệm thu

- [x] Mọi vai trò tạo được hội thoại riêng. POST với `Idempotency-Key` trả `202` và `run_id`. Không nhận chủ sở hữu, thread hay đích từ client. Ghi tuần tự cùng thread.
- [x] SSE có ID tăng dần, `run.started`, `progress` đúng giai đoạn và `heartbeat` khi cần. Chỉ phát `answer.delta` sau khi kiểm toàn bộ câu trả lời an toàn. Client nối thêm, escape HTML/Markdown. Không phát token thô hay cho phép thu hồi.
- [x] Lưu nội dung tin nhắn mã hóa, trạng thái, lý do, câu hỏi viết lại nếu có và profile trước `run.completed`. Tải lại trả cùng kết quả. Không ghi nội dung vào log JSON hay vết run PostgreSQL. Gắn `request_id`, đo thời điểm tiến trình đầu, nội dung đầu và kết thúc từ lượt đầu tiên.
- [x] Không tạo `release_id` bịa, giá trị rỗng ở P1 là PROPOSED. Yêu cầu cần nguồn chưa sẵn sàng trả `UNAVAILABLE`, lời chào an toàn trả `ANSWERED`, ngoài phạm vi rõ ràng trả `ABSTAINED` kèm `out_of_scope`. Không dùng Internet hoặc trí nhớ LLM làm căn cứ.
- [x] Lỗi không thể khôi phục có `error` theo Problem Details, không báo lưu thành công khi ghi thất bại. Tài khoản khác không đọc được run hoặc stream.

## Comments

### Nghiệm thu ngày 12/12/2026

Mốc kiểm tra là `master` tại `0308853`, có bản sửa cách ly tài khoản và đồng bộ phiên của Ticket 01. Triển khai theo từng lát TDD qua Seam 1. [Hướng dẫn chạy và thử](../../../README.md#hỏi-đáp-web-ở-ticket-02) · [Kiểm thử HTTP và SSE](../../../tests/api/test_conversations.py) · [Kiểm thử Web](../../../client/tests/chat.spec.ts).

1. **Hội thoại và phiên.** [Backend](../../../src/ctu_assistant/backend/conversations.py) dùng `require_consent` cho cả REST và SSE. Kiểm tra tạo hội thoại và hỏi bằng USER, LEGAL_OFFICER, ADMIN. Nội dung rỗng, quá 2.000 ký tự, thiếu khóa hay tự truyền chủ sở hữu, thread, đích, release hoặc ngữ cảnh đều bị từ chối. Gửi cùng khóa và nội dung trong một hội thoại trả cùng `202` và `run_id`. Đổi nội dung trả 409. Hai lượt trên cùng thread xử lý tuần tự. Phiên Ticket 01 chỉ có định danh người dùng để lập `user_context`, chưa có thông tin đơn vị hay chức danh.
2. **Luồng thật và an toàn.** [LangGraph](../../../src/ctu_assistant/ai/runtime.py) chạy trong tiến trình qua [interface Python](../../../src/ctu_assistant/ai/public.py). [Caddy](../../../deploy/Caddyfile) chuyển ngay sự kiện, tắt nén trên đường SSE. [Sự kiện](../../../src/ctu_assistant/backend/events.py) có ID tăng, bắt đầu, hiểu câu hỏi, soạn và kiểm tra, heartbeat sau 5 giây im lặng, kể cả khi chờ lượt trước. Chỉ phát `answer.delta` sau khi toàn văn khớp mẫu cho phép và lưu thành công. [Web](../../../client/src/transport/chat.ts) đọc bằng fetch có xác thực qua SDK sinh từ OpenAPI. [Chat](../../../client/src/chat/Chat.tsx) nối văn bản, không diễn giải HTML hoặc Markdown. Thử bản nháp có đoạn nguy hiểm ở cuối, lỗi mô hình và ngắt kết nối. Không lộ bản nháp, không phát sự kiện thu hồi.
3. **Lưu và đo.** [PostgreSQL](../../../migrations/002_conversations.sql) giữ câu hỏi, trả lời và trường viết lại nếu có dưới dạng mã hóa AES-GCM. Khóa ứng dụng riêng, dữ liệu xác thực gắn với chủ sở hữu, hội thoại, lượt và vai trò tin nhắn. Vết run lưu `request_id`, trạng thái, lý do, ngày, profile và ba mốc tính từ khi API nhận xử lý. Kiểm thử trì hoãn commit 200 ms xác nhận mốc có nội dung bao gồm thời gian lưu. Hai mốc cuối đo khi sẵn sàng phát phía API, trước khi ghi xong số đo, không tính đường truyền tới trình duyệt. Đối soát dữ liệu mã hóa, log và vết run không thấy nguyên văn mẫu thử. F5 giữ đúng hội thoại được chọn. Hết hạn bộ đệm vẫn đọc được bản lưu.
4. **Phạm vi P1.** Chạy thường dùng quy tắc và mẫu `ctu-templates-v1`. [ChatModelPort](../../../src/ctu_assistant/models.py) nhận [adapter giả](../../../tests/fakes/service.py) chỉ trong kiểm thử. Lời chào và câu hỏi về khả năng trả `ANSWERED`. Thiếu nguồn trả `UNAVAILABLE/source_unavailable`. Ngoài phạm vi rõ ràng trả `ABSTAINED/out_of_scope`. Không dựng Graph Release, không tạo trích dẫn, không gọi Internet hoặc LLM thật. `release_id = null` ở P1 giữ nhãn PROPOSED.
5. **Lỗi và cách ly.** Chặn ghi tin trợ lý và chặn ghi số đo bằng ràng buộc PostgreSQL thử. Cả hai trả `error` kèm Problem Details và mã yêu cầu ban đầu, không phát nội dung hoặc `run.completed`. Khi lỗi ghi số đo sau khi đã ghi bản mã, bản mã chưa hoàn tất bị ẩn khỏi lịch sử. Chưa xác thực nhận 401, chưa đồng ý nhận 403. ADMIN khác nhận 404 khi đọc, gửi, xem run hoặc mở stream của chủ cũ. Thử đổi tài khoản lúc làm mới phiên, mất phản hồi 202 và mất SSE trên Chromium.

### Standards

Rà soát phát hiện ba điểm cần chỉnh và một chỗ lặp. Đã ràng buộc chủ sở hữu trong truy vấn, ghi bền số đo trước khi công bố hoàn tất, cấu hình thời gian giữ sự kiện qua `SSE_KEEP_SECONDS` và dùng chung hàm tạo dữ liệu xác thực AES-GCM.

### Spec

Đã xử lý bốn phát hiện gồm nhận diện lời chào và câu hỏi thông dụng, mất số đo khi ghi lỗi, F5 mở nhầm hội thoại và thiếu heartbeat khi chờ cùng thread. Cả hai hướng rà soát cùng phát hiện lỗi số đo. Kiểm thử đã tái hiện trước khi sửa và đạt sau khi sửa.

### Hồi quy và minh chứng

- `uv run --frozen pytest -q --tb=short` đạt **43/43** trong 48,31 giây, gồm 18 ca Ticket 01 và 25 ca Ticket 02. Bộ hỏi đáp dùng HTTPS qua Caddy, Uvicorn, PostgreSQL 17 testcontainers và adapter kịch bản. Thử thêm độ trễ, lỗi ghi và kiểm tra log trong môi trường cô lập.
- `deploy/test-web.ps1` đạt **19/19** trong 38,1 giây, gồm 13 ca phiên và 6 ca chat. Lần chạy chung đầu tiên đạt 17/19 do cùng IP loopback chạm hạn mức 120. Chỉ stack Playwright nâng lên 300 yêu cầu/IP/60 giây. Giữ nguyên hạn mức tài khoản và mặc định Web. Đã dọn stack thử.
- Kiểm tra riêng bằng Chromium với adapter thử chờ 6 giây đạt **1/1**. Lúc đang soạn chỉ thấy câu hỏi, tiến trình và nút gửi bị khóa. Nội dung xuất hiện sau khi hoàn tất. Giao diện không dùng bộ đếm để thay đổi giai đoạn.
- `uv lock --check`, Ruff, kiểm định dạng, mypy, xuất OpenAPI, sinh SDK, TypeScript, Vite, Docker build và `git diff --check` đạt. `npm audit` báo 0 lỗ hổng. Vite còn hai cảnh báo `MODULE_LEVEL_DIRECTIVE` từ lucide-react.
- Đã kiểm tra 6 kích thước từ 320 đến 1440 px. [Trạng thái trống](../evidence/02/chat-empty.png) · [Desktop](../evidence/02/chat-desktop.png) · [Tiến trình](../evidence/02/chat-progress.png) · [Mất kết nối](../evidence/02/chat-offline.png) · [Tablet](../evidence/02/chat-tablet.png) · [Điện thoại khi mở](../evidence/02/chat-mobile-empty.png) · [Chat điện thoại](../evidence/02/chat-mobile.png) · [Thanh bên](../evidence/02/chat-drawer.png).
- **Giới hạn.** Mới kiểm Chromium nền, chưa thử thiết bị thật. Bộ quy tắc chỉ bao quát một số cách diễn đạt tiếng Việt, câu chưa nhận diện chuyển sang nhánh cần nguồn. Chưa có trả lời pháp lý, LLM thật, tự nối lại hoặc hủy lượt. Bản này dùng một worker API. Giữ riêng `.secrets/message_key` để giải mã lịch sử. Không sửa dataset, quyết định CONFIRMED hay ticket sau.

### Mở lại và nghiệm thu sau code-review độc lập (12/12/2026)

Tách thay đổi từ `master` sang nhánh `codex/02-hoi-dap-dau-tien`, giữ nguyên toàn bộ công việc chưa commit và đưa `.kiro/`, `.serena/`, `skills-lock.json` vào [.gitignore](../../../.gitignore). Tái hiện đỏ trước khi sửa theo từng lát TDD cho toàn bộ 13 phát hiện (7 Spec, 6 Standards).

- **Nhóm High (3 Spec, 1 Standards).**
  1. [Runtime](../../../src/ctu_assistant/ai/runtime.py) bắt mọi lỗi từ `ChatModelPort` thành `UNAVAILABLE/model_unavailable` (phân biệt thông điệp lỗi model với lỗi kiểm chứng) và bảo toàn `asyncio.CancelledError`.
  2. [Runs.save](../../../src/ctu_assistant/backend/conversations.py) gộp `INSERT app.messages`, `SET CONSTRAINTS ALL IMMEDIATE`, `UPDATE app.runs` và `UPDATE app.conversations` trong cùng một giao dịch PostgreSQL nguyên tử; không còn bản ghi assistant mồ côi khi ghi thất bại, vẫn đo đúng độ trễ ràng buộc trì hoãn 200 ms.
  3. [Stream](../../../src/ctu_assistant/backend/events.py) chuyển sang heartbeat trực tiếp theo từng subscriber (`asyncio.wait_for`), không dùng timer nền, không lưu heartbeat vào bộ đệm phát lại, có `Stream.close()`. [Runs.produce](../../../src/ctu_assistant/backend/conversations.py) xử lý riêng `CancelledError`, bắt ngoại lệ rộng quanh `mark_failed` để không làm sập `TaskGroup` hay hủy run của người dùng khác, đồng thời ghi nhận `pending_failures` để tự đối soát về `failed` khi DB hồi phục.
  4. Chuyển toàn bộ thay đổi Ticket 02 sang nhánh `codex/02-hoi-dap-dau-tien`, dọn sạch tệp công cụ khỏi `git status`.
- **Nhóm Medium (3 Spec, 3 Standards).**
  1. [LangGraph](../../../src/ctu_assistant/ai/runtime.py) dùng `add_conditional_edges` tách nhánh `meta` (`understanding → generating → verifying`) khỏi nhánh cố định `source`/`outside` (chỉ phát `understanding`), đồng thời đổi `OUT_OF_SCOPE` sang `search()` để nhận diện câu ngoài phạm vi có tiền tố lịch sự và phân biệt rõ `UNAVAILABLE` với `ABSTAINED` trên cả API và [Chat](../../../client/src/chat/Chat.tsx).
  2. [Chat](../../../client/src/chat/Chat.tsx) tách lỗi chặn tải trang (`blocking`) khỏi cảnh báo lượt cũ kẹt `running` hoặc rớt SSE để không khóa vĩnh viễn ô nhập.
  3. [transport/chat.ts](../../../client/src/transport/chat.ts) và [transport/session.ts](../../../client/src/transport/session.ts) parse `response.json()` an toàn khi proxy trả thân rỗng hoặc HTML 502 (không lộ `SyntaxError`).
  4. [Runs](../../../src/ctu_assistant/backend/conversations.py) thay khóa `admission` toàn cục bằng khóa theo `conversation_id` (`WeakValueDictionary`), bỏ `SELECT *` để không nạp `key_hash` ở `get_run()`, hỗ trợ `Last-Event-ID` trên `GET /runs/{run_id}/events`.
- **Nhóm Low (1 Spec, 2 Standards).** Bổ sung `LIMIT` an toàn (`100` hội thoại, `200` tin nhắn; phân trang cursor thuộc Ticket 22), xóa `history.state` khi đăng xuất hoặc đổi tài khoản ([main.tsx](../../../client/src/app/main.tsx)), sắp xếp tường minh `CASE m.role WHEN 'user' THEN 0 ELSE 1 END`, dùng `id` ổn định thay chỉ số mảng trong React, gom 4 màu/bóng viết cứng vào [tokens.css](../../../client/src/app/tokens.css), thêm fallback tự giãn `textarea` khi trình duyệt chưa hỗ trợ `field-sizing: content`, và gom cấu hình `SSE_HEARTBEAT_SECONDS`, `MODEL_TIMEOUT_SECONDS`, `APP_TIMEZONE` (`ZoneInfo`) tại [api.py](../../../src/ctu_assistant/api.py) và [compose.yaml](../../../deploy/compose.yaml).
- **Hồi quy sau sửa (5/5 tiêu chí đạt).**
  - `uv run --frozen pytest -q --tb=short`: **51/51 đạt** (62,54s — 18 ca Ticket 01 + 33 ca Ticket 02 trên PostgreSQL 17.11 thật + Caddy + Uvicorn).
  - `deploy/test-web.ps1`: **22/22 đạt** (1,6 phút — 13 ca phiên + 9 ca chat trên Docker Compose + Chromium).
  - Playwright chạy lặp và đảo nhóm (`--repeat-each=2`, `IP_LIMIT=1200` trên stack thử): **44/44 đạt** (2,6 phút), đã dọn toàn bộ container/volume/image thử.
  - `uv lock --check`, Ruff lint/format, `mypy --strict` (14 tệp), xuất OpenAPI, sinh SDK, `tsc --noEmit`, `vite build`, Docker build (`api` và `proxy`), `npm audit` (0 lỗ hổng) và `git diff --check`: **Đạt**.
- **Chưa thuộc phạm vi Ticket 02.** Model local thật (`vLLM`/`Ollama`, Ticket 03); tự nối lại SSE, nút hủy `cancel_run`, hàng đợi admission control và đối soát run mồ côi khi khởi động lại API (Ticket 04); phân trang cursor đầy đủ (Ticket 22). Chưa commit, push hoặc merge.

### Sửa hai lỗi chặn merge sau code-review lần 2 (12/12/2026)

Rà soát lần 2 phát hiện hai lỗi do đợt sửa trước gây ra. Mỗi lỗi có test Seam 1 qua Caddy và PostgreSQL thật, đã chạy đỏ đúng triệu chứng trước khi sửa.

- **B1. Lịch sử lấy 200 tin cũ nhất.** Nguyên nhân: sắp tăng dần rồi mới `LIMIT`. [history()](../../../src/ctu_assistant/backend/conversations.py) lấy 200 tin mới nhất trong subquery sắp giảm dần, rồi trả lại theo thứ tự tăng dần. [Test 101 lượt](../../../tests/api/test_conversations.py) kiểm tra tải lại trả đúng lượt 2–101, đúng thứ tự, lượt cuối `completed/ABSTAINED/out_of_scope`. Trước khi sửa, danh sách bắt đầu từ lượt 1 và thiếu lượt mới nhất.
- **B2. Mất pending failure khi giao dịch rollback.** Nguyên nhân: `reconcile_failed` dùng chung giao dịch với request và `pop` trước commit, nên một 404 sau đó hủy lệnh ghi `failed`. `Runs.reconcile_failed(user_id)` nay đối soát từng run trong giao dịch riêng, chỉ `pop` sau commit thành công. Nếu `DatabaseError` thì giữ lại để lần đọc sau của chủ sở hữu thử lại. `history()` và `get_run()` gọi đối soát trước khi mở giao dịch đọc. Test chặn cả ghi câu trả lời lẫn ghi `failed` bằng ràng buộc thử, gỡ ràng buộc, gọi GET hội thoại không tồn tại nhận 404, rồi xác nhận run là `failed`. Trước khi sửa, run kẹt `running`.
- **N1. `Last-Event-ID` không dùng được.** Giá trị không phải chữ số ASCII hoặc dài hơn 9 ký tự được coi như không có, phát lại toàn bộ run. Test gửi byte `0xB2` và 5.000 chữ số. Trước khi sửa trả 500.
- **Hạ tầng thử.** API thử ở `tests/fakes/service.py` nâng `account_limit` lên 1.000 để một tài khoản gửi được 101 lượt. Hạn mức thật vẫn do 18 ca Ticket 01 kiểm. Hai ca in-process đổi lời gọi theo chữ ký mới của `reconcile_failed`, không đổi assertion.
- **Kết quả.** `pytest`: **54/54 đạt** (60s, thêm 3 ca). `deploy/test-web.ps1`: **22/22 đạt** (44,9s), đã dọn stack thử. `uv lock --check`, Ruff lint/format, `mypy --strict` (14 tệp), xuất OpenAPI, sinh SDK, `tsc --noEmit`, `vite build`, Docker build `api` và `proxy`, `npm audit` (0 lỗ hổng), `git diff --check`: **Đạt**. Toàn bộ test của 13 phát hiện cũ vẫn đạt, không tái phát.
- **Ngoài phạm vi.** N2, N3, N4 của lần rà soát 2 giữ nguyên. Chưa commit, push hoặc merge.
