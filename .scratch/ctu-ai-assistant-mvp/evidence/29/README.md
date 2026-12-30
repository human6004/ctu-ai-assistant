# Ticket 29 · Tài khoản, hồ sơ và phiên

Ngày 22/12/2026 · Nhánh `codex/29-account-session` · gốc `c86b26e` có Ticket 05. Chỉ kiểm với tài khoản thử, PostgreSQL cô lập, Caddy HTTPS, Chromium và bộ giả lập của dự án. Không đọc dataset hay gọi model ngoài. [Ticket và Comments](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/29-cap-va-quan-ly-tai-khoan.md) · [Thiết kế trước và sau](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/evidence/29/design.md) · [Quá trình review](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/evidence/29/reviews.md) · [Tệp thay đổi](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/evidence/29/files.md).

## Kiến trúc sau tích hợp

```text
Web / giao diện Mobile
├─ ADMIN Web, hồ sơ → transport/accounts → SDK từ OpenAPI
├─ Chat → POST tạo, POST gửi, GET đối soát, REST và SSE của 04
└─ SessionViews → SessionVault → Web Crypto → IndexedDB
                        ↑ chỉ sau xác thực, đồng ý và cookie khớp phiên
Caddy HTTPS → FastAPI
├─ identity → phiên, quyền, cấp khóa, thu hồi
├─ accounts → phân quyền, khóa hàng, kiểm version và audit
└─ conversations → kiểm chủ và phiên → ai.public.UserContext
                 ↘ PostgreSQL 17, migration 004
```

[API](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/docs/API_DESIGN.md) dưới `/api/v1`. Mở rộng GET /me. Thêm GET /me/units, PATCH /me/preferences, GET /me/session-key, POST /admin/users/search, POST /admin/users, GET và PATCH /admin/users/{id}. Tìm email qua body, lọc vai trò và trạng thái, phân trang cursor. Không đổi hợp đồng 04. Sinh lại SDK theo CI, thư mục sinh nằm ngoài Git.

[Migration 004](../../../../migrations/004_account_session.sql) bổ sung UUID duy nhất cho từng dòng phiên, kể cả phiên cũ. Thêm locked, version, unit_id, position, form_of_address và bảng account_units có tên chuẩn hóa duy nhất. Không đổi 001–003. Test nâng 003 thử lỗi DDL giữa chừng, so sánh snapshot trước và sau rollback, chạy lại hai lần, kiểm hash, hạn dùng, xoay cookie và đăng nhập với mật khẩu cũ. Kiểm cả FK, unique, index, audit, hội thoại, run, tin và dữ liệu chống trùng.

## Quyền thực tế

| Thao tác | USER | LEGAL_OFFICER | ADMIN |
|---|---|---|---|
| Hồ sơ, đồng ý, đổi mật khẩu, đăng xuất | Chính mình | Chính mình | Chính mình |
| Đơn vị có sẵn, chức danh, xưng hô | Chính mình | Chính mình | Chính mình |
| Khóa phiên, Chat, lịch sử, đối soát, SSE, Dừng | Đúng phiên và chủ | Đúng phiên và chủ | Đúng phiên và chủ |
| Khu vực pháp chế trên Web | Không | Có | Có |
| Tìm và xem tài khoản | Không | Không | Cả ba vai trò |
| Cấp, khóa, mở khóa, sửa công tác, đổi vai trò | Không | Không | Chỉ USER và LEGAL_OFFICER |
| Nâng lên ADMIN, quản trị ADMIN, đặt lại mật khẩu hộ, giả danh | Không | Không | Không |

Chế độ USER chỉ đổi giao diện. Di động chỉ có khu vực cá nhân. Chức năng sử dụng sau đồng ý tuân thủ require_consent. Hồ sơ cá nhân không nhận vai trò, email, mã chủ hoặc giới tính. Tách account_unit_id khỏi org_id pháp lý. Backend tạo UserContext có kiểu từ chủ và hồ sơ lưu tại DB. Vai trò phần mềm không suy ra đối tượng pháp lý.

## Vòng đời

- Mỗi đăng nhập mở một login_session_id. Refresh một lần xoay cả hai token trên cùng hàng, giữ ID. Access token ở RAM. Refresh token nằm trong cookie HttpOnly, Secure, SameSite Strict. F5 mất phản hồi xoay cookie vẫn từ chối cookie cũ và yêu cầu đăng nhập lại theo 01.
- Đăng xuất kết thúc phiên tương ứng. Đổi mật khẩu, đổi quyền và khóa kết thúc tất cả phiên đích trong giao dịch. Mở khóa yêu cầu đăng nhập lại. Backend kiểm trước ghi và từng sự kiện SSE hoặc heartbeat. Không tự hủy run đã nhận.
- [ADR-0006](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/docs/adr/0006-khoi-phuc-phien-web.md) quy định HKDF-SHA-256 với bí mật riêng, mã chủ và mã phiên. Trình duyệt dùng CryptoKey AES-GCM không xuất được, chỉ ở RAM. Dùng IV mới và ràng buộc phiên, origin, loại bản ghi, tham chiếu khi mở bản mã. IndexedDB không nhận token, khóa giải mã, nháp hay nội dung hội thoại.
- Mỗi yêu cầu tạo và gửi có khóa chống trùng riêng. Chờ transaction hoàn tất rồi mới POST. Khi mất kết quả, dùng GET chỉ đọc. Hỏng một mục không ngăn đọc mục còn nguyên. Chặn gửi nếu không xác minh đủ dấu chờ. Thử lại thủ công cùng nội dung dùng đúng khóa còn chờ. Web Locks tuần tự hóa cập nhật kho theo phiên và đích. Thẻ đọc không nhận dấu chờ của thẻ gửi. BroadcastChannel chỉ báo đổi trạng thái.

## Ma trận nghiệm thu

| Mục | Kết quả | Đối chiếu mã kiểm thử |
|---|---|---|
| AC1 · Cấp và đăng nhập, từ chối trùng và sai quyền | PASS | tests/api/test_identity.py kiểm HTTP, từ chối 403 cho hai vai trò, 409 khi tạo đua. accounts29.spec.ts cấp cả hai vai trò và đăng nhập |
| AC2 · Khóa, mở khóa, đổi quyền, phiên cũ và audit | PASS | test_management_racing_refresh_revokes_all_logins, test_logout_while_refresh_rotates_revokes_same_login, test_management_audit_failure_rolls_back_revocation, test_sse_ends_on_revocation_without_cancelling_run, hai thiết bị và tab nền trong session29 |
| AC3 · Lưu công tác, xưng hô, không tự nâng quyền | PASS | test_profile_ownership_and_admin_optimistic_updates, hai ngữ cảnh khác nhau ở test_conversations, accounts29 kiểm xung đột, lưu và F5 |
| AC4 · Chế độ USER | PASS | shell.spec.ts kiểm không có request đổi quyền, trở lại chỉ đọc danh sách trong production. admin.spec và accounts29 kiểm Back, F5, menu và tài khoản |
| 04.1 · Mất 201, 202, GET lỗi, Back/Forward, F5, đa tab | PASS | chat.spec, session29, user.spec. Với phản hồi mất sau commit, mỗi ca 1 POST tạo và 1 refresh. Mất 201 có 0 POST gửi và 0 lượt model giả. Mất 202 có 1 POST gửi và 1 lượt model giả. Mỗi ca 1 GET đối soát khi yêu cầu đọc lại |
| 04.2 · Đổi phiên, thu hồi, phản hồi muộn và refresh bị gián đoạn | PASS | identity.spec, Guard52, session29, accounts29 và API. Kiểm đổi người, cùng người đăng nhập lại, đổi mật khẩu ở tab khác, khóa và vai trò khi refresh, POST hoặc GET đang chờ |
| 04.3 · Lỗi kho, mất khóa, dữ liệu riêng | PASS | sessionViews.test, session29, user.spec và test_images. Hủy transaction sau request success, hỏng hoặc mất riêng một mục, sai phiên, mạng gián đoạn, kiểm hình dạng bản mã, URL, history, storage, tín hiệu và ảnh production |
| 04.4 · Phục hồi bộ lọc 52 | PASS | user.spec kiểm từ khóa, số hiệu, lĩnh vực, hiệu lực, ngày xét, chi tiết, hai thẻ, Back/Forward, F5 và đăng nhập mới. Kiểm trên giao diện tra cứu mẫu với xác thực thật |
| Dữ liệu văn bản thật, suy luận pháp lý, danh mục chính thức, bảo mật liên thông, APK | DEFERRED | Ngoài phạm vi 29. Thuộc 32, 18, 36, 47, 30 và 39 |

## Kiểm tra trước và sau

| Gate | Trước thay mã | Sau tích hợp |
|---|---|---|
| uv lock --check, Ruff check, Ruff format --check, mypy strict, ESLint | PASS | PASS |
| Pytest đầy đủ, gồm kiểm import, chu trình, HTTP/SSE, PostgreSQL, Docker build API và proxy, kiểm từng lớp production | 103/103 | 124/124 |
| Node | 19/19 | 20/20 |
| Xuất OpenAPI, sinh SDK, tsc, Vite | PASS | PASS |
| Chromium preview qua deploy/test-web.ps1 | 182/183 | 221/221 |
| Chromium production, cổng 9443 | 7/7 + 9/9 sau khi tách đợt | 7/7 + 9/9 + 6/6 |
| pip-audit, npm audit đầy đủ, npm audit --omit=dev | 0 phát hiện | 0 phát hiện |
| git diff --check | PASS | PASS |

Baseline preview lỗi ở admin.spec, giữ chế độ USER qua F5. Đã sửa việc thay history.state khi mở Chat. Baseline production chạy hai nhóm liên tiếp trên cùng IP từng trượt 2 ca do hạn mức. Chạy riêng nhóm thứ hai đạt 9/9. Sau tích hợp, chia ba nhóm theo thời điểm hết cửa sổ quota trên DB thử, giữ 120/IP và 60/tài khoản. Không tăng hạn mức production.

Đợt preview trung gian 204/205. Một ca cũ đợi nút “Tra cứu mới” cả khi đã có khóa. Bổ sung xác nhận form mới trống sau F5 rồi chủ động chặn cấp khóa để giữ cả yêu cầu gốc. Kiểm tra chuyển chế độ vẫn đòi 0 request khi ở chế độ USER. Khi quay về Quản trị ở production, kiểm chính xác một POST tìm kiếm không có bộ lọc, HTTP 200, không đổi quyền.

Lượt tiếp theo 213/214 phát hiện F5 ngay khi quay lại danh sách có thể đi trước giao dịch lưu bản sao. Đã loại ghi thừa và kiểm đường menu từ chi tiết. Thêm ca thứ 215. Bản production không chứa màn tra cứu mẫu, tệp JavaScript production do Vite tạo vẫn cùng tên băm sau hai sửa này. Xem [review 52](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/evidence/29/reviews.md).

Một lượt 214/215 trượt kiểm lưu lượng khi chặn mô-đun Pháp chế. Đăng ký chặn trước đăng nhập và theo dõi suốt vòng đời trang cho cả 53 và 54. Không hạ assertion. Kiểm lặp 10/10 và toàn bộ preview 215/215 trong 9,6 phút trên database mới. Pytest ở vòng đó đạt 120/120 trong 156,07 giây.

### Kiểm lại sau review độc lập

Kết quả cột cuối thuộc vòng kiểm trước khi đưa lên nhánh, sau các [bản sửa và thử chẩn đoán lỗi](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/evidence/29/reviews.md#review-độc-lập-trước-khi-phát-hành-nhánh). Pytest 124/124, Node 20/20, Chromium preview 221/221 và production 22/22. Preview chạy qua Compose có bộ giả lập suy luận. Production dùng image mặc định không có fixture, hạn mức 120/IP và 60/tài khoản. Đã kiểm vai trò ADMIN qua phản hồi GET /me khi F5 ở chế độ USER. Đã thử rời hồ sơ khi refresh đang chờ cả 401 và 429. Các bước xuất hợp đồng, sinh SDK, build, lint, kiểu dữ liệu và audit đều chạy lại. Vòng đầu Ruff phát hiện lỗi định dạng và import trong test mới, ESLint gặp tệp probe tạm vừa dọn. Đã sửa và kiểm lại đủ 14 bước sau khi kết thúc probe. Các lượt GitHub Actions xem trực tiếp theo SHA trên PR và nhánh master.

### Cách chạy lại

Dùng worktree riêng, Docker Desktop, Python 3.12 qua uv và Node 24. Cài theo lock, dùng cấu hình kiểm thử của dự án. Không dùng volume, thông tin đăng nhập hoặc trình duyệt làm việc. Các lệnh từ gốc repo.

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

Để thử production cục bộ, dùng cửa sổ PowerShell riêng khi 9443 rảnh. Chạy các nhóm trong các cửa sổ hạn mức riêng, giữ nguyên biến môi trường trong cùng tiến trình.

```powershell
$run = 'check-' + [guid]::NewGuid().ToString('N')
$env:COMPOSE_PROJECT_NAME = "ctu01-$run"
$env:CTU_SECRET_DIR = "../.secrets/$run"
$env:CTU_PORT = '9443'
$env:ADMIN_EMAIL = 'admin@example.org'
$env:VITE_UI_PREVIEW = '0'
& ./deploy/start.ps1
npm.cmd --prefix client test -- shell.spec.ts production04.spec.ts
npm.cmd --prefix client test -- user.spec.ts chat.spec.ts --grep '04 · mất (create|send) |Review52 E1 E2|Race52 E4|Guard52 E3 E6'
npm.cmd --prefix client test -- accounts29.spec.ts
```

Mở https://localhost:9443 trong hồ sơ trình duyệt thử. Dùng ADMIN thử và tệp admin_password của đúng project vừa tạo, không in ra console. Vào **Quản trị** để cấp tài khoản. Dùng trình duyệt tách biệt để đăng nhập tài khoản vừa cấp, chọn **Tài khoản**, sửa hồ sơ và tải lại. Đổi vai trò từ ADMIN rồi kiểm tra yêu cầu đăng nhập lại. Dừng riêng project này bằng `docker compose -p $env:COMPOSE_PROJECT_NAME -f deploy/compose.yaml stop`.

## Giao diện

Kiểm Chromium, trường và nút có nhãn, bàn phím Enter/Escape, focus khi đóng hộp thoại, điều hướng, vùng chạm, thu hẹp và cuộn ngang. Điện thoại dùng viewport và cầu nối mô phỏng. Không khẳng định đạt toàn bộ WCAG, chưa chạy trình đọc màn hình thật.

[ADMIN Web](accounts-web.png) · [ADMIN 320 px](accounts-narrow.png) · [Hồ sơ Web](profile-web.png) · [Hồ sơ Mobile 390 px](profile-mobile.png). Ảnh từ tài khoản thử, không chụp trường mật khẩu đang nhập.

## Giới hạn

- Máy chủ từ chối cấp lại khóa sau thu hồi. Tab kiểm lại khi hiện trang, quay lại từ nền, có mạng và theo lịch 60 giây. Trình duyệt có thể trì hoãn hẹn giờ. Không thể thu hồi tuyệt đối dữ liệu đã tới tab offline, bảo đảm xóa vật lý RAM hoặc dùng mã hóa để thay phòng chống XSS.
- Dọn bản mã khi biết phiên kết thúc là nỗ lực cục bộ. Có thể còn bản mã khi kho bị chặn hoặc tab đã đóng. Mất bí mật gốc làm mất khả năng khôi phục bản mã cũ. Bảo vệ bí mật này tách khỏi DB và message_key. Trình duyệt thiếu Web Locks không thể bảo đảm thao tác ghi biên nhận gửi đồng thời, ứng dụng từ chối gửi. Lịch sử API vẫn kiểm theo chủ.
- Trong lúc chạy đỏ, chẩn đoán kiểm thử từng in mật khẩu thử ngẫu nhiên. Tài khoản và kho thử đó đã được hủy. Không đưa log thô vào bằng chứng. Xem [nguyên nhân, cách chặn tại nguồn và kiểm soát đầu ra khi test thất bại](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/evidence/29/reviews.md#thử-chẩn-đoán-lỗi-có-kiểm-soát).
- Khi mất cả biên nhận và mọi dấu tham chiếu, không thể tái dựng khóa chống trùng cũ. Không tự gửi lại. Kiểm lịch sử trước khi quyết định thao tác mới. Phục hồi bộ lọc và chi tiết chỉ kiểm với nguồn mẫu 52. Không khẳng định đã có tra cứu văn bản thật.
- Không đổi dependency, chính sách refresh, quyền theo văn bản hoặc quyết định ngoài A1–E1. Không dùng dữ liệu thật hay thực hiện nghiệp vụ 18, 36, 47. Không deploy.
