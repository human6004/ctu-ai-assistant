# Ticket 38 · Tra lại ai đã thay đổi tài khoản và cấu hình

Nhánh `codex/38-audit-log` từ `1438bbe`, ngày 22–23/12/2026. [Ticket](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/38-tra-cuu-audit.md) · [Kế hoạch](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/evidence/38/plan.md) · [API](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/docs/API_DESIGN.md#nhật-ký-thao-tác-ở-ticket-38) · [Review](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/evidence/38/review.md).

## Kết quả trước và sau

| Kiểm tra cục bộ | Baseline 1438bbe | Sau review cuối |
|---|---|---|
| uv lock --check, Ruff lint và format, mypy strict, ESLint | Đạt | Đạt |
| Pytest gồm import, chu trình, HTTP, SSE, PostgreSQL, build và kiểm từng lớp image API và proxy | 124/124 (182,90 s) | 145/145 (216,78 s) |
| FastAPI → OpenAPI → SDK TypeScript, tsc và Vite | Đạt | Đạt |
| Node | 20/20 | 20/20 |
| Playwright preview | 221/221 (11 phút) | 221/221 (13,9 phút) |
| Playwright production | 22/22 (7 + 9 + 6) | 29/29 (7 + 9 + 6 + 7) |
| pip-audit, npm audit, npm audit --omit=dev | 0 phát hiện | 0 phát hiện |

Không cộng các lượt chạy riêng vào tổng. Sinh OpenAPI và SDK hai lần, so SHA-256 của 18 tệp gồm hợp đồng và mã sinh. Kiểm thêm `git diff --check`, tiêu chí gốc, liên kết bằng chứng, dữ liệu nhạy cảm và dấu fixture trong JS production. Xem [review cuối và điều tra lần trượt trung gian](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/evidence/38/review.md#điều-tra-lần-trượt-trung-gian).

Các lượt chạy dùng project thử riêng. Preview cuối dùng script gốc trên 9443. Bản sao kiểm production dùng 10443 để chạy song song, chỉ thay cổng trong địa chỉ và kiểm tra cổng của bộ thử. Đối chiếu từng tệp đầu vào với worktree. Lệnh bên dưới dùng 9443 cho cả hai khi chạy lần lượt. Pytest dùng cổng ngẫu nhiên của testcontainers. Không dùng stack làm việc, dataset hay model local. Kết quả trong bảng là cục bộ. Trạng thái GitHub Actions được theo dõi riêng trên PR và master.

## Ảnh nghiệm thu

[320 px](audit-320.png) · [390 px](audit-390.png) · [768 px](audit-768.png) · [820 px](audit-820.png) · [1024 px](audit-1024.png) · [1440 px](audit-1440.png).

Ảnh production từ tài khoản và mã yêu cầu thử. Playwright che email lúc chụp. Đã xem lại từng ảnh sau khi sửa khoảng cách viền focus. Kiểm Enter mở, Space đóng, Shift+Tab rời dòng, nhãn điều khiển, chiều rộng nội dung và vị trí viền focus. Ảnh Web hẹp dùng chiều cao 1500 px để ghi đủ bộ lọc và chi tiết.

## Phạm vi và luồng dữ liệu

1. Khi đăng nhập, đổi mật khẩu hoặc quản lý tài khoản, lệnh nghiệp vụ ghi kết quả qua `audit.record`. Thành công nằm trong cùng giao dịch với thay đổi. Nếu rollback, middleware gọi `identity.audit_failure` bằng giao dịch khác. Nếu việc ghi lỗi cũng thất bại, không thể bảo đảm có sự kiện bền vững. Lỗi PostgreSQL khi ghi thất bại được báo bằng 503.
2. ADMIN mở **Quản trị → Audit Log** trên Web. Màn 54 dùng chung danh sách và điều khiển mở chi tiết giữa preview và production. Bản thường chỉ gọi SDK qua `transport/audit`. Bộ lọc nằm trong body. Danh sách, chi tiết và mốc trang trước chỉ ở RAM. Không thêm trường vào URL, history hay kho phiên.
3. Caddy → FastAPI → `operations` kiểm ADMIN và đồng ý qua 29, truy vấn SQL tham số hóa, kiểm lại phiên sau khi đọc. Danh sách lấy tối đa `limit + 1` hàng theo cặp thời điểm và UUID giảm dần. Đọc chi tiết dùng khóa chính. Không tạo sự kiện chỉ vì xem nhật ký.
4. [005](../../../../migrations/005_audit_reader.sql) bổ sung SELECT sáu cột và chỉ mục `audit_recent`. Giữ nguyên 001–004 và dữ liệu cũ. API không có lệnh sửa, xóa. Role ứng dụng không được UPDATE, DELETE hoặc TRUNCATE. Chủ PostgreSQL vẫn có quyền quản trị DB.
5. 01 và 29 giữ nghiệp vụ tài khoản. 38 nối tra cứu. 47 kiểm chéo các module khi có. Sự kiện cấu hình dùng fixture, chưa có lệnh cấu hình thật. Không chạy model local, Builder hay KG.

## Ma trận nghiệm thu

| Tiêu chí | Kiểm chứng | Ca kiểm |
|---|---|---|
| AC1 · Đúng người, thời điểm, hành động, đối tượng, kết quả và mã yêu cầu | Đối chiếu PostgreSQL với danh sách và chi tiết qua X-Request-ID. Bao gồm đăng nhập, đổi mật khẩu, cấp trùng, sai quyền, khóa, mở khóa và đổi vai trò. Đăng nhập sai với Bearer hợp lệ vẫn có actor anonymous và target là tài khoản đích nếu tìm được. | [test_identity.py](../../../../tests/api/test_identity.py) · integration_security_events, parallel_creation_and_management_audit, audit_admin_can_find_login, audit_configuration_event |
| AC1 · Không thành công giả | Lỗi ghi audit khi khóa giữ nguyên tài khoản và phiên. Trigger trì hoãn đến COMMIT khi dòng thành công đã được tạo. Qua HTTPS nhận 500, tài khoản cũ vẫn hoạt động, truy vấn theo mã chỉ có một failure. | management_audit_failure_rolls_back_revocation và [test_admin_audit_via_proxy_survives_rollback_without_private_data](../../../../tests/api/test_conversations.py) |
| AC1 · Lọc và phân trang | Lọc riêng và kết hợp, đầu bao gồm, cuối loại trừ, giờ Việt Nam. Sáu sự kiện cấu hình qua ba trang, năm dòng cùng thời điểm. Chèn sự kiện mới hơn giữa hai trang rồi đọc lại cùng cursor hai lần, phần còn lại không lặp hoặc thiếu dòng. Bản Web dùng 21 sự kiện cùng giờ, trang 20 + 1 và quay lại. Kiểm limit sai kiểu hoặc quá cỡ, cursor hỏng hoặc không tồn tại, trường lạ, thời gian thiếu múi giờ, khoảng đảo hoặc rỗng. | audit_filters_boundaries_and_cursor và [audit38.spec.ts](../../../../client/tests/audit38.spec.ts) |
| AC2 · Chỉ đọc và kiểm quyền | ADMIN có phiên còn hạn và đã đồng ý. USER, LEGAL_OFFICER gọi thẳng cả hai tuyến nhận 403. Không có Bearer, phiên hết hạn, đăng xuất, tài khoản khóa và hết hạn khi chờ khóa bảng hoặc khóa dòng phiên nhận 401. Hạ quyền trong lúc chờ nhận 403, kể cả khi UUID hoặc cursor không tồn tại. Kiểm HTTP 405 và PostgreSQL từ chối sửa, xóa, xóa toàn bảng. | audit_detail_is_admin_only_and_read_only, audit_session_changes_while_waiting_for_read, audit_expiry_while_waiting_for_session_lock, audit_upgrade_004_atomic_repeatable_and_append_only, REST trực tiếp qua HTTPS |
| AC3 · Không lộ dữ liệu | Dò dấu giả, token thực của phiên thử, cookie, bí mật, khóa phiên dẫn xuất, hash, câu hỏi và câu trả lời thử. Đối chiếu DB, phản hồi thành công và lỗi, danh sách, chi tiết, DOM, log API, Caddy và PostgreSQL. | audit_no_private_fields_even_for_legacy_text, admin_audit_via_proxy, đối chiếu mã yêu cầu và dấu riêng tư |
| Hồi quy | Kiểm nâng 004 có dữ liệu, cố ý đổi tên cột khiến GRANT lỗi sau khi tạo chỉ mục, xác nhận rollback rồi bootstrap hai lần. Kiểm tài khoản 29, đổi tab, USER mode, Back/Forward/F5, lỗi mạng, thử lại, phản hồi muộn. | test_identity.py, accounts29, session29, shell, admin, audit38 |

### Quyền riêng tư và giới hạn

- Story 58 và 103, G-04, SECURITY §7, NFR-SC-03. Nhật ký không đọc bảng tin nhắn hoặc Memory. Không đưa email, điện thoại, CCCD, số tài khoản, mật khẩu, hash, token, cookie, API key, bí mật, khóa phiên hay nội dung riêng vào sáu trường. Thử riêng hàng lịch sử chứa chuỗi ngoài danh mục trong ba cột text bằng quyền chủ DB trên testcontainers. API trả null cho từng trường lạ, không sửa hàng. Không kết luận DB cũ đã được làm sạch.
- Story 89 và 100. Người và đối tượng hiển thị bằng UUID hoặc nhãn cố định. Có thể dùng mã từ sự kiện để lọc hoặc chọn chính mình. Không tra ngược email từ Audit Log. Nếu chỉ biết email người khác, màn tài khoản hiện chưa hiển thị UUID để đối chiếu. Giữ nguyên màn 29 theo phạm vi. Story 85 vẫn PROPOSED, LEGAL_OFFICER không có quyền đọc. Cursor và cách ghi thành công, thất bại vẫn PROPOSED.
- Web dùng giờ Việt Nam cho cả hai ngày. Back, Forward và F5 về đúng tuyến, đọc mới khi quay lại, không khôi phục bộ lọc cũ. Giao diện bỏ phản hồi trễ sau đổi truy vấn và đổi phiên. Việc thu hồi trên thiết bị khác vẫn phụ thuộc lúc trình duyệt kết nối và kiểm phiên như 29. Không thể thu lại dữ liệu đã gửi cho thẻ offline.
- Tập ổn định không bỏ hoặc lặp dòng. Không có snapshot xuyên nhiều yêu cầu khi dữ liệu thay đổi. Với 50.000 hàng thử bổ sung trong giao dịch đã rollback, EXPLAIN ANALYZE trên SQL sắp xếp lấy 21 hàng và truy vấn trang sâu đều dùng Index Scan trên audit_recent. Bộ lọc hiếm có thể phải đọc nhiều dòng hơn. Chưa đo tải production.
- Dùng Chromium nền, bàn phím và kiểm tràn ngang. Chưa dùng trình đọc màn hình hay kiểm WCAG đầy đủ. Kích thước hẹp là Web, không cấp quyền ADMIN cho kênh Mobile. Không lưu log thô hay payload vào bằng chứng.

## Tệp thay đổi

| Nhóm | Tệp |
|---|---|
| Backend | `src/ctu_assistant/api.py`, `audit.py`, `bootstrap.py`, `backend/accounts.py`, `backend/identity.py`, `backend/operations.py` trong cùng gói |
| PostgreSQL | `migrations/005_audit_reader.sql` |
| Web | `client/src/admin/Admin.tsx`, `Audit.tsx`, `AuditPreview.tsx`, `admin.css`, `client/src/app/AppShell.tsx`, `client/src/transport/audit.ts` |
| Kiểm thử | `tests/api/test_identity.py`, `tests/api/test_conversations.py`, `client/tests/audit38.spec.ts` |
| Tài liệu | `README.md`, `docs/API_DESIGN.md`, `docs/CODEBASE_DESIGN.md`, `docs/DATABASE_DESIGN.md` |
| Tracker | [README](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/README.md), [Ticket 38](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/38-tra-cuu-audit.md), thư mục này gồm README, plan, review và sáu ảnh PNG |

OpenAPI và SDK được sinh lại theo CI, nằm ngoài Git. Không thay đổi dependency hoặc workflow.

## Chạy lại

Từ gốc worktree riêng có Docker, Python 3.12 qua uv, Node 24, Chromium của Playwright. Không dùng phiên hay volume làm việc. Dùng một cửa sổ PowerShell riêng, cổng 9443 trống. Kiểm tra mã thoát từng bước.

```powershell
uv lock --check
uv sync --locked
npm.cmd --prefix client ci --no-audit
uv run --locked ruff check src tests
uv run --locked ruff format --check src tests
uv run --locked mypy src tests
npm.cmd --prefix client run lint
uv run --locked python src/export_openapi.py
npm.cmd --prefix client run generate
npm.cmd --prefix client run build
node --test 'client/tests/*.unit.ts' 'client/tests/*.test.ts'
uv run --locked pytest -q --tb=line
uv export --locked --no-emit-project --quiet -o .venv/requirements.txt
uvx pip-audit==2.10.1 --strict --disable-pip --require-hashes -r .venv/requirements.txt
npm.cmd --prefix client audit
npm.cmd --prefix client audit --omit=dev
pwsh -NoProfile -File ./deploy/test-web.ps1
git diff --check
```

Pytest đã bao gồm import, chu trình, Docker build và kiểm lớp image. Chạy nhanh ca audit bằng `uv run --locked pytest -q -k "audit or integration_security_events"`. Preview dùng script của dự án. Với production, dùng project mới và chia đợt theo cửa sổ hạn mức 60 giây. Giữ mặc định 120/IP và 60/tài khoản. Chỉ bật `CTU_AUDIT_SCREENSHOTS=1` khi cần tạo lại ảnh.

```powershell
$run = 'check-' + [guid]::NewGuid().ToString('N')
$env:COMPOSE_PROJECT_NAME = "ctu01-$run"
$env:CTU_SECRET_DIR = "../.secrets/$run"
$env:CTU_PORT = '9443'
$env:ADMIN_EMAIL = 'admin@example.org'
$env:VITE_UI_PREVIEW = '0'
try {
    & ./deploy/start.ps1
    npm.cmd --prefix client test -- shell.spec.ts production04.spec.ts
    Start-Sleep -Seconds 62
    npm.cmd --prefix client test -- user.spec.ts chat.spec.ts --grep '04 · mất (create|send) |Review52 E1 E2|Race52 E4|Guard52 E3 E6'
    Start-Sleep -Seconds 62
    npm.cmd --prefix client test -- accounts29.spec.ts
    Start-Sleep -Seconds 62
    npm.cmd --prefix client test -- audit38.spec.ts
} finally {
    docker compose -p "ctu01-$run" -f deploy/compose.yaml down --volumes
    if ($LASTEXITCODE -eq 0) {
        foreach ($file in 'pg_password','api_password','admin_password','message_key','session_key') {
            Remove-Item -LiteralPath ".secrets/$run/$file" -ErrorAction SilentlyContinue
        }
        Remove-Item -LiteralPath ".secrets/$run"
        docker image rm "ctu01-$run-api" "ctu01-$run-proxy"
    }
}
```
