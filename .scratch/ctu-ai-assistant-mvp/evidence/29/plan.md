# Ticket 29 · Kế hoạch triển khai

> **For agentic workers:** Dùng superpowers:subagent-driven-development cho phần độc lập, triển khai từng lát, kiểm chứng trước khi chuyển bước.

**Mục tiêu** — Tích hợp quản lý tài khoản, hồ sơ và phiên mã hóa, giữ hành vi 01, 04, 51–55.
**Kiến trúc** — FastAPI identity quản lý quyền và khóa. Client qua SDK TypeScript, SessionViews và IndexedDB.
**Công nghệ** — Python 3.12, PostgreSQL, Node 24, React, Web Crypto, Playwright.
**Spec** — [Thiết kế A1–E1 đã duyệt](design.md), [Ticket 29](../../issues/29-cap-va-quan-ly-tai-khoan.md).

## Global Constraints

- Chỉ làm trong worktree codex/29-account-session từ c86b26e, giai đoạn triển khai ban đầu dừng trước commit. Tác giả sau đó cho phép commit, push, PR và squash merge khi qua nghiệm thu và các điều kiện tương ứng. Không deploy. Không đọc dataset hay chạm stack 8443.
- Giữ ADR-0002/0004, hợp đồng 04, mọi kiểm thử cũ và hạn mức production. Không thêm dependency. Không tạo fixture trong production.
- Từng hành vi viết test trước, chạy đỏ đúng nguyên nhân rồi sửa, chạy xanh và hồi quy. Không ghi bí mật trong kết quả hoặc log.
- Đọc design.md và ticket trước khi sửa. Kiểm giao dịch qua HTTP/SSE trên DB thử. Không chạy model hoặc nguồn thật. Không triển khai 18, 36, 47.

## Review Focus

1. Hai lượt refresh cùng cookie hoặc đua với khóa, đổi vai trò, đăng xuất.
2. Đăng nhập lại cùng người trong lúc nhận khóa hoặc nhận 201/202.
3. Dòng phiên trước migration giữ đúng token, hạn và ID qua lần cài lại.
4. IndexedDB báo request thành công nhưng transaction abort.
5. Dừng sai run khi nhiều giao dịch chưa xác nhận.

### Task 1 · Backend và migration

- [x] Trong tests/api/test_identity.py và tests/api/test_conversations.py, kiểm nâng 003 có dữ liệu, lỗi và chạy lặp. Kiểm HTTP trực tiếp cả ba vai, đồng thời, audit, role/lock/logout/password, SSE bị thu hồi và ngữ cảnh phiên. Chạy uv run --locked pytest -q theo từng ca trước và sau sửa. Các ca mới phải bắt được thiếu 004, thiếu API, cấp lại khóa cũ hoặc đọc chéo chủ.
- [x] Tạo migrations/004_account_session.sql và nối bootstrap.py. Giữ phiên cũ. Chỉnh src/ctu_assistant/backend/identity.py, api.py, conversations.py, ai/public.py khi cần. Tách router tài khoản nếu có lợi. Cấu hình secret riêng session_key trong deploy/start.ps1, compose.yaml, test-web.ps1, không tự dùng message_key khi thiếu. Test fixture trong tiến trình truyền secret thử độc lập. Không chỉnh Docker stack đang dùng, không chạy Playwright, không tự sinh SDK.
- [x] Thực hiện đầy đủ A1/B1/C1/D1 theo design.md. Chỉ cho tạo mới và đổi giữa USER, LEGAL_OFFICER, bảo vệ mọi ADMIN. Refresh cạnh tranh với đổi quyền/khóa/logout không được làm sống lại phiên. Kiểm thu hồi khi phát SSE, giữ run. Audit request thành công và lỗi. Không đưa thông tin công tác vào log. Cập nhật phiên bản khi sửa.
- [x] Hợp đồng OpenAPI dưới /api/v1. GET /me bổ sung login_session_id: UUID, unit: AccountUnit|null, position: str|null, form_of_address: "Anh/Chị"|"Thầy/Cô"|"Trung tính", version: int. GET /me/session-key operation_id getSessionKey trả {login_session_id: UUID, key: str} Base64 32 byte, kiểm bearer + cookie và đồng ý. API tài khoản theo design.md, báo sớm schema cho UI. Lưu user_context thực từ Backend, tách đơn vị chưa xác minh khỏi mã pháp lý.
- [x] uv run --locked ruff check src tests, ruff format --check, mypy src tests, pytest tests/api và tests/ci/test_imports.py. Báo lệnh và kết quả thật, cả lỗi.

### Task 2 · Phiên, giao dịch và bộ lọc trong trình duyệt

- [x] Test client/tests/sessionViews.test.ts và Playwright kiểm cách ly, khóa muộn, F5, transaction abort trước POST, mất 201/202, GET lỗi, Back/Forward, nhiều đích và nhiều tab. Chạy node --test và Playwright từng ca đỏ.
- [x] client/src/transport/session.ts, app/main.tsx, AppShell.tsx kiểm chủ + ID phiên, phản hồi muộn và sự kiện. app/sessionViews.ts nhận khóa từ getSessionKey và dùng kho mã hóa. Đợi transaction.oncomplete, khi lỗi chặn riêng POST chưa gửi.
- [x] chat/Chat.tsx ghi từng biên nhận và khôi phục chỉ đọc qua transport/chat.ts, không lưu nội dung. documents/Documents.tsx và AppShell.tsx phục hồi năm bộ lọc và chi tiết. Kiểm cũ thiếu khóa bằng lỗi thật. Chạy lại cả node và Chromium.

### Task 3 · Form tài khoản

- [x] Playwright production trong client/tests kiểm cấp, trùng, tìm, lọc, sửa, khóa/mở, vai trò, quyền và reload hồ sơ Web/Mobile, chế độ USER. Thấy đỏ trước khi sửa. Kiểm bàn phím, nhãn, responsive, chụp ảnh thử an toàn.
- [x] Tái dùng client/src/admin/Accounts.tsx, account/SettingsPreview.tsx, app/AppShell.tsx, transport qua SDK sinh tự động. Tách fixture preview, giữ màn chưa tích hợp. Xử lý loading, retry, empty, conflict, confirm. Kiểm lần nữa bằng Playwright production.
- [x] Đối chiếu typecheck, lint, ảnh. Hồi quy preview và production sau khi ghép.

### Task 4 · Nghiệm thu

- [x] Chạy CI 05, build image, audit dev/runtime, kiểm không lộ secret, git diff --check, hai review độc lập, sửa và kiểm lại.
- [x] Đồng bộ ADR và tài liệu bị ảnh hưởng, cập nhật Comments, kết quả từng tiêu chí, giới hạn và đường dẫn ảnh. Chỉ đóng khi đủ bằng chứng.

Kết quả từng nhóm và giới hạn tại [báo cáo nghiệm thu](README.md).
