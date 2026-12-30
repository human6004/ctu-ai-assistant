# 54: Giao diện ADMIN

Status: done

Blocked by: 51

Giai đoạn: UI First · [Quy ước UI-only](../README.md#ui-only)

User story: 87, 89–100, 103

## Mục tiêu

ADMIN có thể đi từ tổng quan đến từng màn hình quản trị trên Web, xem điều kiện vận hành Graph Release và nhận biết sự cố qua số liệu mẫu.

## Phạm vi

Dùng khung [51](51-khung-ung-dung-va-dieu-huong.md) và fixture riêng theo [FUNCTIONAL_DESIGN §2 và §5.2](../../../docs/FUNCTIONAL_DESIGN.md). ADMIN dùng chung khu vực pháp chế của [53](53-ui-legal-officer.md). Hai ticket triển khai độc lập, 54 chỉ phụ trách phần quản trị và vận hành release.

## Thành phần giao diện

- Dashboard quản trị, danh sách tài khoản, biểu mẫu cấp tài khoản và vai trò, cây đơn vị theo thời điểm và đầu mối theo chủ đề.
- Cấu hình model theo nhiệm vụ, lối vào Graph Release chung của 53, điều kiện kích hoạt và rollback, tiến độ tác vụ Builder và embedding.
- Audit Log chỉ đọc và dashboard giám sát cơ bản với sức khỏe dịch vụ, độ trễ, hàng đợi và tài nguyên GPU.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 54 thao tác ADMIN, tác vụ, log và giám sát |
| Backend/Domain Owner | 01 phiên có sẵn |
| Integration Owner | 29 tài khoản, 31 model, 35 lệnh, 36 cây và đề xuất, 37 lối vào J5, 38 audit, 42 đo |
| Acceptance Owner | 54 · Web, chế độ USER, không ghi hoặc thử kết nối |
| Dữ liệu và điều kiện kiểm | UI · fixture ADMIN, không tác động hệ thống thật. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [51](51-khung-ung-dung-va-dieu-huong.md).
- Không có ticket phụ thuộc trực tiếp.
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [03](03-mo-hinh-local.md), [06](06-kiem-tra-snapshot-thu.md), [07](07-dung-dieu-khoan-tren-staging.md), [09](09-xac-minh-va-phe-duyet-release.md), [10](10-kich-hoat-va-rollback-release.md), [29](29-cap-va-quan-ly-tai-khoan.md), [31](31-cau-hinh-model.md), [35](35-dieu-hanh-release-tren-web.md), [36](36-co-cau-va-dau-moi.md), [37](37-phan-loai-phan-hoi.md), [38](38-tra-cuu-audit.md), [41](41-phat-hanh-sua-doi-that.md), [42](42-giam-sat-tu-vet-run.md), [47](47-kiem-tra-quyen-va-an-toan.md).
- Phối hợp ngoài DAG với [53](53-ui-legal-officer.md).

Dùng lại danh sách, bộ lọc, chi tiết và trạng thái Graph Release do 53 sở hữu. Chỉ ADMIN thấy điều kiện vận hành, lý do chặn, kích hoạt, rollback, tác vụ và log kỹ thuật. Lối vào J5 mở hàng đợi của 53. Không tạo bản sao hoặc số chờ riêng.

### Phạm vi UI đã duyệt

| Nhóm | Màn hình và tương tác | Tích hợp sau UI |
|---|---|---|
| Tổng quan quản trị và tài khoản | Đi tới từng công cụ. Lối vào phản hồi mở hàng đợi của 53, mặc định lọc mục chuyển đến ADMIN. Không hiện số phản hồi riêng trên dashboard ADMIN. Lọc theo vai trò hoặc trạng thái. Nhập thử email, mật khẩu ban đầu minh họa, vai trò USER hoặc LEGAL_OFFICER, đơn vị và chức danh. Xem lỗi, đổi vai trò, khóa, mở khóa và hủy. Không thay phiên thật. | 29 cấp tài khoản và kiểm quyền. 51 giữ điều hướng. 37 nối lối vào J5. 47 kiểm chéo. |
| Đơn vị và đầu mối | Xem cây pháp lý chỉ đọc ở hai thời điểm. Tách tên hiển thị, liên hệ và đầu mối theo chủ đề. Tạo và theo dõi đề xuất mẫu, phân biệt thiếu căn cứ và chờ xác minh. 53 xem xét cùng đề xuất. Không sửa trực tiếp cấu trúc. | 36 quản lý vòng đời, kiểm cây và kết quả qua 20. 34 xác minh. Xem [quyết định 36](../reviews/ticket-ownership-audit.md#co-cau-36). |
| Cấu hình model | Chọn nhiệm vụ và profile, sửa endpoint mẫu rồi hủy. Phân biệt đầu vào lỗi, chưa thử, đang thử, kết quả thành công mẫu hoặc thất bại. Thử không đồng nghĩa đã lưu. Phân biệt local chạy chính với API model cho thử riêng. Không lộ bí mật, gọi model hoặc tự chuyển cloud. | 31 thử và lưu cấu hình. 03 cung cấp adapter. |
| Vận hành Graph Release · J6 | Gắn vào chi tiết chung của 53 theo cùng release_id. 54 sở hữu phần thao tác Approved → Active và Retired → Active. Ghi rõ người và thời điểm của từng bước trên mẫu, kể cả khi một ADMIN làm cả hai bước. Có mẫu chưa duyệt, bản trước không còn dùng được và lý do bị chặn. Không đổi active thật. | 10 chuyển đích. 35 nối Web và kiểm luồng chung. |
| Tác vụ và giám sát cơ bản | Từ tổng quan tới Builder hoặc embedding đang chạy, lỗi hoặc đã xong theo mẫu. Log kỹ thuật đã che. Xem dịch vụ, hàng đợi, p50/p95, GPU và KV cache. Phân biệt 0, chưa có số đo, dịch vụ lỗi. Không tự đặt ngưỡng SLA. | 35 nối tác vụ. 42 tổng hợp dữ liệu vận hành. 48 đo tải. |
| Audit Log | Lọc theo người, ngày và hành động. Xem đối tượng, kết quả và request_id minh họa, kể cả thao tác lỗi. Chỉ đọc. Không lộ khóa, dữ liệu riêng, chat hay memory. Tách khỏi log tác vụ. | 38 nối nhật ký. 47 kiểm phạm vi và che dữ liệu. |

### Hai mức nghiệm thu

**UI Acceptance.** Kiểm từng nhóm trên trình duyệt với fixture cô lập có nhãn, tách hồi quy 01–02. Ghi vai trò, kênh, kích thước, responsive, trạng thái, tương tác, điều hướng, bàn phím, focus và nhãn hỗ trợ. Kiểm mạng và bản build mặc định. Không ghi thật từ mẫu, không báo thành công giả, không xây Backend, API, DB, Builder hoặc chạy model thật cho fixture.

**Functional Acceptance.** Ticket chức năng nối API và cơ sở dữ liệu thật, kiểm quyền, nghiệp vụ, AI/KG khi áp dụng, lỗi, đọc lại và liên thông qua các seam gốc. Ghi bằng chứng riêng theo [quy ước](../README.md#acceptance). UI đạt không đóng phần chức năng.

## Tiêu chí nghiệm thu

- [x] ADMIN mở được từng khu vực từ dashboard. USER, LEGAL_OFFICER và ADMIN đang ở chế độ USER không thấy khu vực quản trị. Chuyển lại vẫn đúng tài khoản. Phân biệt đang tải, chưa có dữ liệu và lỗi.
- [x] Lọc tài khoản theo vai trò hoặc trạng thái. Xem trước cấp USER hoặc LEGAL_OFFICER, đổi vai trò, khóa và mở khóa. Biểu mẫu báo lỗi đầu vào và hủy được, không đổi phiên hay trạng thái tài khoản thật.
- [x] Chọn hai mốc để xem cây đơn vị mẫu chỉ đọc. Tách tên hiển thị, liên hệ và đầu mối gợi ý theo chủ đề khỏi cơ cấu pháp lý. Đề xuất đổi cơ cấu có ô căn cứ và trạng thái chờ xác minh, không sửa trực tiếp cây.
- [x] Chọn thử profile theo nhiệm vụ, sửa endpoint mẫu rồi hủy để trở về giá trị ban đầu. Phân biệt local chạy chính với API model chỉ cho bộ thử riêng được phép theo [ADR-0001](../../../docs/adr/0001-hai-che-do-mo-hinh.md). Không tự chuyển sang cloud, lộ khóa hoặc báo kết nối thành công.
- [x] Phân biệt xác nhận nội dung với kích hoạt `Approved → Active` và rollback `Retired → Active`. Chỉ xem trước thao tác hợp lệ, nêu lý do khi bản trước không còn khả dụng. Thấy riêng người và thời điểm từng bước trên mẫu. Không đổi bản active.
- [x] Lọc Audit Log theo người, thời gian hoặc hành động, mở đúng đối tượng, kết quả và `request_id`. Không có nút sửa, xóa nhật ký. Audit và log tác vụ không lộ bí mật, dữ liệu nhạy cảm, nội dung chat hay bộ nhớ.
- [x] Từ dashboard mở được tác vụ đang chạy hoặc lỗi. Trang giám sát hiển thị sức khỏe dịch vụ, p50/p95, hàng đợi, GPU và KV cache theo fixture. Phân biệt giá trị 0 với trạng thái chưa có số liệu. Không báo hệ thống khỏe khi thiếu dữ liệu.

## Seam kiểm thử

Trên trình duyệt, kiểm menu ba vai trò và hai chế độ ADMIN. Dùng fixture tài khoản bị khóa, hai cây đơn vị, release chưa duyệt và đã duyệt, bản không thể rollback, nhật ký đã che, dịch vụ lỗi và GPU thiếu số liệu. Hủy biểu mẫu, tải lại và kiểm tra mạng để xác nhận không ghi dữ liệu, không thử kết nối. Hợp đồng thật kiểm tại Seam 1 ở các ticket tương ứng.

## Ngoài phạm vi

Không thay RBAC, cấp tài khoản, lưu cấu hình, gọi model, điều hành release, đọc log hay đo hệ thống thật (10, 29, 31, 35–36, 38, 42, 47). Không xây màn hình sao lưu, khôi phục, chọn model chính thức hay đặt SLA.

## Comments

### 14/12/2026 · Nghiệm thu Web UI First

**UI Acceptance: PASS** · 7/7 tiêu chí gốc, 6/6 nhóm giao diện.

**Functional Acceptance: DEFERRED** · Chỉ nghiệm thu giao diện với dữ liệu mẫu.

Nền `origin/master` tại `eda4f8b4763512fc346a096ced3b2470ee8a4ea2` đã có Ticket 53 (#6). Worktree mới dùng `codex/ui-54-admin-web` vì `codex/ui-54-admin` đã có worktree riêng. Giữ logo CTU, Be Vietnam Pro, `tokens.css`, `AppShell`, `uiPreview`, `StateView` và `PreviewDialog` qua `SampleDialog`. Không thêm dependency dự án.

#### Kết quả theo thứ tự tiêu chí

1. [Tổng quan](../evidence/54/dashboard-1440.png) mở từng công cụ, phân biệt [đang tải](../evidence/54/state-loading.png), [trống](../evidence/54/state-empty.png), [lỗi và thử lại](../evidence/54/state-error.png). J5 mở [hàng đợi của 53](../evidence/54/j5-admin.png) tại `#/legal/feedback/admin`, lọc đầu mối ADMIN, không đếm lại. USER và LEGAL_OFFICER bị chặn cả khi nhập URL quản trị trực tiếp. LEGAL_OFFICER vẫn dùng Pháp chế. [ADMIN ở chế độ USER](../evidence/54/user-mode.png) không thấy cả hai khu vực, kể cả qua Back, Forward, F5. Quay lại đúng tài khoản. Đạt cả ca hồi quy khi đang có hội thoại của Ticket 53.
2. [Tài khoản](../evidence/54/accounts-1440.png) lọc kết hợp vai trò và trạng thái. Xem trước [cấp USER hoặc LEGAL_OFFICER](../evidence/54/create.png), đổi vai trò, khóa và mở khóa. Kiểm [lỗi nhập](../evidence/54/account-error-320.png), trùng email, giới hạn mật khẩu theo schema và chức danh. Hủy, mở lại và tải lại không đổi danh sách hay phiên.
3. Cây chỉ đọc [01/01/2025](../evidence/54/organization-2025.png) và [10/12/2026](../evidence/54/organization-1440.png). Tách tên hiển thị, liên hệ và đầu mối. [Thiếu căn cứ](../evidence/54/proposal-error.png) giữ bản đang nhập. Khi đủ căn cứ, cùng CC-04 hiện ở [màn xác minh của 53](../evidence/54/proposal-review.png). Hủy khôi phục mẫu ban đầu. Kết quả chấp nhận hoặc bác bỏ chỉ minh họa, không sửa cây.
4. [Profile theo nhiệm vụ](../evidence/54/models-1440.png) ưu tiên Local LLM. [API model](../evidence/54/api-model.png) chỉ cho bộ thử riêng theo ADR-0001. Kiểm URL không hợp lệ, chưa thử, đang thử, thành công mẫu, [thất bại mẫu](../evidence/54/models.png), thử lại, hủy giữa chừng và đổi nhiệm vụ. Không gọi endpoint, lưu bí mật, chọn model chính thức hay tự chuyển cloud.
5. J6 dùng danh sách, bộ lọc, chi tiết và nguồn trạng thái `#/legal/releases` của 53. Chỉ ADMIN thấy vận hành. [GR-03 Approved → Active](../evidence/54/activate-1440.png) và [GR-04 Retired → Active](../evidence/54/Retired.png) là hai giả định độc lập về đích thứ hai theo ADR-0005. Hủy và F5 vẫn giữ GR-06 Active. [GR-07 chưa phê duyệt](../evidence/54/j6-GR-07.png) và [GR-02 đã bị ghi đè](../evidence/54/j6-GR-02.png) có lý do chặn. [GR-06](../evidence/54/j6-GR-06.png) ghi riêng cùng người duyệt lúc 08:15 và kích hoạt lúc 09:00 ngày 10/12/2026.
6. [Audit Log chỉ đọc](../evidence/54/audit.png) lọc theo người, ngày và hành động. Mở đối tượng, kết quả, `request_id` và lý do thất bại. Không sửa hoặc xóa. Không đưa thông tin xác thực, hội thoại hay Memory vào audit hoặc log kỹ thuật.
7. Tổng quan dẫn tới [tác vụ](../evidence/54/jobs-1440.png) Builder và embedding, tiến độ, trạng thái chạy, xong, lỗi và [log kỹ thuật đã che](../evidence/54/jobs-failed.png). Theo dõi dịch vụ, hàng đợi, p50/p95, GPU và KV cache. Phân biệt [giá trị 0](../evidence/54/monitoring-zero.png), [thiếu số liệu](../evidence/54/monitoring-missing.png), [không có GPU](../evidence/54/monitoring-no-gpu.png) và [dịch vụ lỗi](../evidence/54/monitoring-1440.png). Không suy diễn hệ thống khỏe khi thiếu số liệu hoặc tự đặt SLA.

#### TDD và kiểm thử

- [Playwright 54](../../../client/tests/admin.spec.ts) đi từ ca đỏ cho từng nhóm đến giao diện chạy được rồi rút gọn mã dùng chung. Đã tái hiện và sửa trạng thái CC-04 mâu thuẫn, điều kiện J6 dễ hiểu nhầm, cờ rollback lẫn trong JavaScript của Pháp chế, màu kết quả khi thử lại, mô tả lỗi, vị trí kết quả ở chiều cao 720px và focus sau khi hủy hoặc xem trước.
- [48 ảnh Web](../evidence/54/) gồm 46 ảnh preview và 2 ảnh production. Kiểm [320×640](../evidence/54/dashboard-320.png), [390×844](../evidence/54/dashboard-390.png), [768×1024](../evidence/54/dashboard-768.png), [820×1180](../evidence/54/dashboard-820.png), [1024×768](../evidence/54/dashboard-1024.png) và [1440×900](../evidence/54/dashboard-1440.png). Kiểm tràn ngang, giảm chuyển động, Tab, Enter, Escape, trả focus, nhãn và mô tả lỗi. Axe-core 4.14.1 quét toàn trang 31 tình huống × 6 kích thước. Đã xử lý tương phản khi đổi nút của CC-04. Còn 92 lần ghi nhận duy nhất một lỗi cũ của 51 trên `.shell-account`. Không có vi phạm mới thuộc 54. Chưa kiểm thủ công bằng trình đọc màn hình.
- Playwright ghi nhận các yêu cầu phiên sẵn có gồm đăng nhập, đồng ý điều khoản và làm mới, cùng GET hồ sơ và danh sách hội thoại. Không có yêu cầu ghi từ thao tác mẫu hoặc gọi dịch vụ bên ngoài. Kiểm cả nội dung JavaScript tải bởi USER và LEGAL_OFFICER. Đề xuất nhập thử chỉ dùng chung trong giao diện ADMIN của tab hiện tại, xóa khi hủy, chuyển chế độ USER hoặc tải lại.
- Node 15/15, Pytest 54/54, TypeScript và Vite build đạt. `npm audit` và `npm audit --omit=dev` cùng 0 lỗ hổng. `git diff --check` đạt. Còn 2 cảnh báo `MODULE_LEVEL_DIRECTIVE` của lucide-react.
- Playwright Chromium qua `deploy/test-web.ps1` trên Compose thử riêng đạt 129/129 trong 4,9 phút. Hồi quy 01 đạt 13/13, 02 đạt 9/9, 51 đạt 5/5, 52 đạt 63/63, 53 đạt 20/20. Ticket 54 đạt 19/19. Không sửa hạn mức hay cấu hình triển khai.
- Bản mặc định [Vite](../evidence/54/production-vite.png) và [Docker](../evidence/54/production-docker.png) cùng 23 tệp, trùng SHA-256 khi ghép đường dẫn đã sắp thứ tự với nội dung từng tệp. Quét 35 chuỗi cùng tên gói và tệp mẫu, cả hai bản có 0 dấu vết. Bản đối chứng preview có 9 tệp riêng, khớp 32 chuỗi. Trình duyệt mở 15 tuyến mỗi bản, kể cả khi thêm `?VITE_UI_PREVIEW=1`. Chỉ tải JavaScript chính. Production giữ màn hình chờ tích hợp của 51. Dùng giới hạn mặc định 120/IP và 60/tài khoản.

#### Review độc lập

- **Standards** phát hiện rủi ro J6 (P2). Đã tách kịch bản. Đã sửa màu kết quả model, trạng thái thử lại, focus CC-04, tên đơn vị và phần lặp trong khung tải, ca kiểm. Vòng cuối xác nhận 0 Blocking, 0 Major, 0 P2, 0 Minor đang mở.
- **Spec** phát hiện hai Major/P2 ở CC-04 và J6, một Minor về cờ rollback. Vòng sau xác nhận 0 Blocking, 0 Major, 0 P2, 0 Minor đang mở. Hai lượt review đọc mã độc lập. Kết quả chạy kiểm thử ghi riêng ở trên.

#### Theo dõi ngoài phạm vi

- Giữ mở hai follow-up của 51 gồm P2 về UUID hội thoại cũ trong `history.state.conversation` và P3 về `label-content-name-mismatch` của nút hồ sơ. Không thay trạng thái ticket khác, không triển khai 55.
- Kiểm bổ sung trên Docker mặc định thấy tải lại đúng lúc `POST /api/v1/auth/refresh` đang chạy có thể đưa về đăng nhập. Tái hiện với USER ở `#/account` và ADMIN ở `#/admin/audit`, kể cả khi không vào chế độ USER. Yêu cầu đầu bị `net::ERR_ABORTED`, lượt sau nhận 401. F5 sau khi hồ sơ hiện đầy đủ giữ đúng tài khoản và chế độ. Ghi nhận riêng cho luồng phiên 01, chưa xác định nguyên nhân phía server hay sửa nghiệp vụ.
- Nghiệm thu thật chờ 29 về tài khoản, 34/36 về cơ cấu, 03/31 về model, 06–10/35/41 về Graph Release và tác vụ, 37 về phản hồi, 38 về audit, 42/48 về số liệu và đo tải, 47 về quyền và cách ly. Chưa nối nghiệp vụ, kiểm dữ liệu thật hoặc xác nhận quyết định TBD/PROPOSED.

### 14/12/2026 · Review độc lập cuối cùng trước khi xuất bản trên `codex/ui-54-admin-web`

**Kết luận xuất bản: ĐẠT.** **UI Acceptance: PASS** (7/7 tiêu chí gốc, 6/6 nhóm giao diện). **Functional Acceptance: DEFERRED** (giữ nguyên ranh giới UI-only, chưa nối Backend/DB/Builder/LLM/dataset; toàn bộ UI First chưa hoàn tất vì còn Ticket 55 và 2 follow-up của Ticket 51).

- **Đối chiếu nhánh & phạm vi:** Base khớp `master`/`origin/master` tại `eda4f8b4763512fc346a096ced3b2470ee8a4ea2`; 69 tệp thay đổi (9 sửa, 60 mới gồm 11 tệp `client/src/admin/`, `client/tests/admin.spec.ts`, 48 ảnh `evidence/54/`). Không sửa Backend, dataset hay worktree khác.
- **Review Standards (0 Blocking, 0 Major, 0 P2):** Tuân thủ ranh giới module `CODEBASE_DESIGN`, tái dùng `tokens.css`, `StateView`, `SampleDialog`/`PreviewDialog`, `Filter`, `passwordRules` sinh từ OpenAPI; không thêm dependency. Ghi chú Minor/Informational không chặn: (1) `.admin .preview-dialog button:disabled` trong [admin.css](../../../client/src/admin/admin.css) trùng một phần với `.admin .btn-primary:disabled`; (2) fallback `<Suspense>`/`.catch()` của `ReleaseOperations` trong [Releases.tsx](../../../client/src/legal/Releases.tsx) chưa bọc `.shell-card`; (3) `Jobs.tsx` chưa có nhánh danh sách trống (bộ mẫu hiện phủ đủ 2×3 tổ hợp, sẽ bổ sung khi tích hợp 35) và lỗi URL ở `Models.tsx` dùng `role="alert"` thay vì nối vào `aria-describedby`.
- **Review Spec (0 Blocking, 0 Major, 0 P2, 0 Minor):** Khớp đủ 6/6 nhóm và 7/7 tiêu chí gốc; không hồi quy 51/52/53; dùng duy nhất danh sách/chi tiết Graph Release (`#/legal/releases`) và hàng đợi J5 (`#/legal/feedback/admin`, không đếm số riêng trên dashboard ADMIN) của 53; cùng đề xuất CC-04 giữa `Organization.tsx` và `Review.tsx`; `LEGAL_OFFICER` không tải chunk `Admin`/`ReleaseOperations`/`releaseEvents` hay nhận chuỗi dữ liệu vận hành ADMIN.
- **Xác minh lỗi F5 đúng lúc refresh phiên:** Xác nhận tồn tại từ cơ chế xoay refresh token dùng một lần của Ticket 01 ([identity.py](../../../src/ctu_assistant/backend/identity.py#L184-L205), [session.ts](../../../client/src/transport/session.ts#L81-L92), [main.tsx](../../../client/src/app/main.tsx#L40)), Ticket 54 không chạm mã xác thực/phiên. Khi F5 hủy request trước khi trình duyệt nhận `Set-Cookie` mới, server đã tiêu thụ token cũ nên lượt kế trả 401 và đưa về đăng nhập an toàn: không nhầm tài khoản, không rò rỉ dữ liệu, không dùng phiên sai, đăng nhập lại ngay không bị khóa. Ghi nhận follow-up riêng thuộc Ticket 01.
- **Kiểm thử cuối trên phiên bản xuất bản:**
  - Node unit: **15/15** (`navigation.unit.ts` 5/5, `sessionViews.test.ts` 10/10).
  - Pytest: **54/54** (`uv run --frozen pytest -q --tb=short`, 68,96s).
  - Playwright qua Docker Compose (`deploy/test-web.ps1`, `VITE_UI_PREVIEW=1`): **129/129** trong 4,9 phút (`identity` 13/13, `chat` 9/9, `shell` 5/5, `user` 63/63, `legal` 20/20, `admin` 19/19 — gồm responsive 320/390/768/820/1024/1440px, giám sát mạng 0 API ghi từ fixture/0 gọi model/0 gọi ngoài, kiểm nội dung JS tải bởi USER & LEGAL_OFFICER).
  - TypeScript (`tsc --noEmit`) & Vite production build (`VITE_UI_PREVIEW` tắt): đạt (23 tệp, 0 dấu vết fixture qua 35 chuỗi, còn 2 cảnh báo `MODULE_LEVEL_DIRECTIVE` của `lucide-react`).
  - Docker image production (`VITE_UI_PREVIEW=0`, hạn mức mặc định 120/IP và 60/tài khoản): `/srv` trong container khớp SHA-256 23/23 tệp với `client/dist`, 0 dấu vết fixture; `shell.spec.ts` đạt **5/5**; kiểm 15 tuyến (gồm `?VITE_UI_PREVIEW=1`) chỉ tải 1 bundle JS chính và giữ màn chờ của 51.
  - Accessibility `axe-core` 4.14.1: **90 lượt quét** toàn trang (30 màn hình/trạng thái/hộp thoại × 1440/390/320px), **0 vi phạm mới thuộc Ticket 54** (chỉ 24 lần ghi nhận lỗi P3 sẵn có của Ticket 51 trên `.shell-account`).
  - `npm audit` và `npm audit --omit=dev`: **0 lỗ hổng**. `git diff --check`: sạch. Quét secret 22 tệp văn bản thay đổi/mới: **0 phát hiện**.

### 14/12/2026 · Kiểm lại trong bản tổng nghiệm thu UI First

**UI Acceptance PASS** · 7/7 tiêu chí, 6/6 nhóm, quản trị 19/19. Kiểm chế độ USER, J5, J6 và CC-04 dùng chung với 53. Không gọi model hoặc thay đổi release thật. [Mất phản hồi refresh khi F5](01-dang-nhap-web.md#refresh-f5) đã được tác giả chấp nhận là giới hạn trải nghiệm, còn mở để đánh giá ở 29. [Báo cáo chung](../reviews/ui-first-final-acceptance.md) ghi kết quả sau [sửa P2/P3 của 51](51-khung-ung-dung-va-dieu-huong.md#follow-up-51). Functional Acceptance của phần chưa tích hợp DEFERRED.

### Tích hợp Ticket 29 · 22/12/2026

Bản thường nối danh sách, cấp tài khoản, đơn vị công tác, chức danh, thay đổi vai trò và khóa hoặc mở khóa với API của 29. Giữ form minh họa tách riêng ở preview. Không mở thêm nghiệp vụ tổ chức, audit hay vận hành. Xem [kết quả 29](../evidence/29/README.md) và [ADR-0006](../../../docs/adr/0006-khoi-phuc-phien-web.md).
