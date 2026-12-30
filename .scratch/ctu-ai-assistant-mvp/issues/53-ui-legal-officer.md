# 53: Giao diện LEGAL_OFFICER

Status: done

Blocked by: 51

Giai đoạn: UI First · [Quy ước UI-only](../README.md#ui-only)

User story: 71–84, 87, 103

## Mục tiêu

Từ tổng quan pháp chế, LEGAL_OFFICER và ADMIN có thể lần theo cảnh báo tới văn bản, đối chiếu căn cứ, xem điều kiện phê duyệt Graph Release và rà soát một phản hồi mẫu.

## Phạm vi

Khu vực pháp chế trên Web trong khung [51](51-khung-ung-dung-va-dieu-huong.md), theo [FUNCTIONAL_DESIGN §2, §5.2 và J4–J6](../../../docs/FUNCTIONAL_DESIGN.md). Dùng fixture riêng cho văn bản, đoạn nguồn, báo cáo, release và phản hồi. Trường metadata minh họa theo story 72, danh sách cuối vẫn TBD.

## Thành phần giao diện

- Dashboard pháp chế, danh sách có bộ lọc, chi tiết văn bản, biểu mẫu metadata, dòng thời gian phiên bản và quan hệ pháp lý.
- Màn hình đối chiếu nguyên văn, lỗi và đề xuất chờ xác minh. Danh sách Graph Release, trạng thái dựng, báo cáo kiểm tra, chênh lệch và bước phê duyệt nội dung.
- Hàng đợi phản hồi, chi tiết lượt được chia sẻ, phân loại và ghi chú xử lý.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 53 pháp chế, hàng đợi J5 và màn hình Graph Release chung |
| Backend/Domain Owner | 01 phiên có sẵn |
| Integration Owner | 33 khai báo, 34 xác minh cả đề xuất từ 36, 35 J6, 37 phản hồi, 40 upload |
| Acceptance Owner | 53 · Web, ba vai, hủy, tải lại, không ghi |
| Dữ liệu và điều kiện kiểm | UI · fixture pháp chế, không chạy Builder hoặc ghi thật. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [51](51-khung-ung-dung-va-dieu-huong.md).
- Không có ticket phụ thuộc trực tiếp.
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [06](06-kiem-tra-snapshot-thu.md), [07](07-dung-dieu-khoan-tren-staging.md), [08](08-doi-chieu-quan-he-phap-ly.md), [09](09-xac-minh-va-phe-duyet-release.md), [10](10-kich-hoat-va-rollback-release.md), [12](12-tiep-nhan-snapshot-that.md), [13](13-anh-xa-van-ban-that.md), [28](28-phan-hoi-va-tim-lai-can-cu.md), [33](33-khai-bao-van-ban.md), [34](34-doi-chieu-va-xac-minh.md), [35](35-dieu-hanh-release-tren-web.md), [36](36-co-cau-va-dau-moi.md), [37](37-phan-loai-phan-hoi.md), [40](40-tai-tep-theo-b06.md), [41](41-phat-hanh-sua-doi-that.md), [47](47-kiem-tra-quyen-va-an-toan.md), [50](50-doi-chieu-nghiep-vu-tren-tap-that.md).
- Phối hợp ngoài DAG với [54](54-ui-admin.md).

Dùng chung một nguồn trạng thái Graph Release và một hàng đợi phản hồi cho LEGAL_OFFICER và ADMIN theo quyền. Cùng đề xuất tổ chức với 54. FR-LO-06 vẫn Could-have.

### Phạm vi UI đã duyệt

| Nhóm | Màn hình và tương tác | Tích hợp sau UI |
|---|---|---|
| Tổng quan pháp chế | Số văn bản, bản đang hoạt động, cảnh báo, số phản hồi chờ khớp danh sách mẫu. Mở đúng mục từ số liệu. Phân biệt chưa có release, dữ liệu trống, đang tải và lỗi. | 37 lấy số liệu và điều hướng vào hàng đợi. |
| Quản lý văn bản và tiếp nhận · J4 | Lọc, mở, xem trước khai báo mới, sửa metadata, hủy, xem lịch sử và lý do xóa mềm. Chọn từ tệp minh họa có sẵn. Xem trạng thái chờ bàn giao, có kết quả hoặc lỗi. Không mở tệp thật, không chốt trường metadata, bước chuẩn bị dữ liệu B-06 vẫn TBD. | 33 khai báo và lịch sử. 40 nhận tệp khi đủ đầu vào. 41 kiểm J4 thật. |
| Phiên bản, hiệu lực và quan hệ | Dòng thời gian, điều khoản, chuyển tiếp, thay đổi chưa phát hành so với bản đang phục vụ. Xem hai chiều, nguồn, đích, loại tác động, ngày và căn cứ. Nhập thử rồi hủy. Phân biệt thiếu đích, chưa xác minh và đã xác minh. | 33 ghi tác động. 08 dựng quan hệ. 34 nối chi tiết đã đối chiếu. |
| Đối chiếu và xác minh | Từ cảnh báo mở đúng đoạn nguồn minh họa. Kiểm trường hợp thiếu tệp hoặc nguyên văn lệch. Nhận và xem xét cùng đề xuất cơ cấu từ 54, xem trước chấp nhận có căn cứ hoặc bác có lý do. Xác minh một mục không tự duyệt cả bản. | 34 xác minh từng mục. 36 theo dõi kết quả cơ cấu. 09 giữ bước duyệt release. |
| Graph Release · J6 | 53 sở hữu duy nhất danh sách, bộ lọc, chi tiết, thao tác chạy Builder mẫu, trạng thái và lỗi dựng, báo cáo, so sánh và duyệt Verified → Approved. Nêu lý do chưa thể duyệt. Không chạy job thật. LEGAL_OFFICER không có lệnh kích hoạt hoặc rollback. | 06–10 giữ nghiệp vụ. 35 tích hợp J6 theo [phân công đã duyệt](../reviews/ticket-ownership-audit.md#graph-release-web). |
| Phản hồi · J5 | Một danh sách chung có bộ lọc, chi tiết, phân loại và trạng thái xử lý. Chỉ hiện câu hỏi gốc, câu viết lại, câu trả lời, căn cứ, `release_id` và ghi chú của lượt được chia sẻ. Thử phân loại lỗi dữ liệu, lỗi truy xuất, lỗi diễn giải hoặc ngoài phạm vi. Xem mẫu chuyển đầu mối, người xử lý, ghi chú, lịch sử xử lý, hủy và đối chiếu số chờ. Không mở được lượt khác, memory hay toàn hội thoại. | 28 giới hạn dữ liệu chia sẻ. 37 nối nghiệp vụ và lưu lịch sử. 47 kiểm quyền theo [quyết định J5](../reviews/ticket-ownership-audit.md#tich-hop-j5). |

### Hai mức nghiệm thu

**UI Acceptance.** Kiểm từng nhóm trên trình duyệt với fixture cô lập có nhãn, tách hồi quy 01–02. Ghi vai trò, kênh, kích thước, responsive, trạng thái, tương tác, điều hướng, bàn phím, focus và nhãn hỗ trợ. Kiểm mạng và bản build mặc định. Không ghi thật từ mẫu, không báo thành công giả, không xây Backend, API, DB, Builder hoặc chạy model thật cho fixture.

**Functional Acceptance.** Ticket chức năng nối API và cơ sở dữ liệu thật, kiểm quyền, nghiệp vụ, AI/KG khi áp dụng, lỗi, đọc lại và liên thông qua các seam gốc. Ghi bằng chứng riêng theo [quy ước](../README.md#acceptance). UI đạt không đóng phần chức năng.

## Tiêu chí nghiệm thu

- [x] Tổng quan hiện số văn bản, release đang hoạt động, cảnh báo và số phản hồi chờ khớp với danh sách mẫu. Chọn cảnh báo hoặc số phản hồi mở đúng mục. Phân biệt chưa có release, đang tải, danh sách trống và lỗi.
- [x] Lọc và mở đúng văn bản. Xem cấu trúc điều khoản, phiên bản và chuyển tiếp. Sửa thử số hiệu, trích yếu, cơ quan hoặc các ngày rồi hủy để trở về giá trị mẫu. Phân biệt bản “đã sửa, chưa phát hành” với bản đang phục vụ.
- [x] Xem căn cứ, dẫn chiếu, sửa đổi, thay thế và bãi bỏ theo chiều vào và ra. Thấy nguồn, đích, ngày áp dụng và cảnh báo khi thiếu đích hoặc chưa xác minh. Từ lỗi mở được đoạn đối chiếu mẫu, thiếu nguồn thì báo rõ.
- [x] Mở đề xuất chờ xác minh, nhập thử căn cứ hoặc lý do bác bỏ rồi hủy. Xem báo cáo kiểm tra và chênh lệch giữa hai release. Chỉ bản `Verified` cho xem trước bước xác nhận nội dung sang `Approved`. Bản lỗi nêu lý do bị chặn. Không đổi trạng thái hoặc báo đã duyệt.
- [x] Chỉ hiển thị câu hỏi gốc, câu viết lại, câu trả lời, căn cứ, `release_id` và ghi chú của lượt được gửi. Chọn thử nhóm lỗi dữ liệu, truy xuất, diễn giải hoặc ngoài phạm vi và nhập ghi chú cục bộ. Không mở được lượt khác, toàn hội thoại hay bộ nhớ.
- [x] USER không thấy khu vực pháp chế. LEGAL_OFFICER và ADMIN cùng xem được nghiệp vụ trên. LEGAL_OFFICER không thấy kích hoạt, rollback, quản lý tài khoản hoặc cấu hình model.

## Seam kiểm thử

Kiểm bổ trợ trên trình duyệt với ba vai trò. Đi từ dashboard qua hai phiên bản văn bản, một quan hệ chưa rõ, báo cáo lỗi và bản `Verified`. Mở phản hồi mẫu chỉ chứa một lượt. Đối chiếu giao diện sau khi hủy và tải lại, kiểm tra không có yêu cầu ghi. Nghiệm thu API và Builder vẫn qua Seam 1 và 2 ở ticket chức năng.

## Ngoài phạm vi

Không upload, đọc tệp thật, sửa registry, chạy Builder, xác minh, phê duyệt hoặc lưu phản hồi thật (08–09, 28, 33–35, 37, 40–41). B-06 vẫn TBD. Giao diện kích hoạt và rollback thuộc [54](54-ui-admin.md). Quyền xem audit văn bản của LEGAL_OFFICER vẫn PROPOSED.

## Comments

### 13/12/2026 · Nghiệm thu giao diện Web trên `codex/ui-53-legal-officer`

**UI Acceptance: PASS** · 6/6 tiêu chí gốc, 6/6 nhóm giao diện. **Functional Acceptance: DEFERRED**.

Base `origin/master` tại `f3cd6bd5a24a82383e91d6f1f2b0e00f6f7c1eb4`. [51](51-khung-ung-dung-va-dieu-huong.md) đã `done` phần khung. [AppShell](../../../client/src/app/AppShell.tsx) kiểm tuyến và chế độ trước khi tải [giao diện Pháp chế](../../../client/src/legal/Legal.tsx). [uiPreview](../../../client/src/app/preview.ts) dùng chung với 52. [Dữ liệu mẫu](../../../client/src/legal/legal.sample.ts) chỉ dùng trong bản xem trước, với nhãn trên trang và trong hộp thoại. Mở `#/legal` bằng Vite dev hoặc build với `VITE_UI_PREVIEW=1`. Dùng lại logo CTU, Be Vietnam Pro, `tokens.css`, `StateView` và `PreviewDialog`. Không thêm dependency dự án.

#### Đối chiếu sáu tiêu chí và sáu nhóm

1. **AC1 · Tổng quan.** 5 văn bản, 1 release Active (GR-06), 7 cảnh báo trong 8 mục đối chiếu và 2 phản hồi chờ trong 3 phản hồi. Đã mở đúng danh sách, bộ lọc, đoạn nguồn, chi tiết bản đang phục vụ. Đã kiểm tra các trạng thái có dữ liệu, chưa có release, đang tải, trống, lỗi và thử lại, gồm cả lỗi tải mô-đun. [Tổng quan 1440](../evidence/53/legal-dashboard-1440.png) · [320](../evidence/53/legal-dashboard-320.png).
2. **AC2 · Văn bản và tiếp nhận J4.** Tìm và lọc kết hợp, bỏ lọc, xem chi tiết, lịch sử khai báo và lý do xóa mềm. Phân biệt đang phục vụ, đã sửa chưa phát hành, chờ bàn giao, lỗi và có kết quả mẫu. Đã chọn tên tệp minh họa, sửa thử số hiệu, trích yếu, cơ quan và hai ngày. Hủy, Escape và F5 trả dữ liệu mẫu. Không chọn tệp trên máy. [Danh sách](../evidence/53/legal-documents-1440.png) · [Metadata](../evidence/53/legal-metadata-390.png).
3. **AC2–3 · Phiên bản, hiệu lực và quan hệ.** Mở hai phiên bản khoản 1 Điều 2, mốc hiệu lực và chuyển tiếp. Cùng một quan hệ hiển thị theo hai chiều, có nguồn, đích, ngày áp dụng, căn cứ và xác minh. Đã kiểm tra dẫn chiếu, căn cứ, hướng dẫn, sửa đổi, thay thế, bãi bỏ, thiếu đích và cạnh chưa phân loại. Khai báo thử rồi hủy. [Phiên bản](../evidence/53/legal-versions-1440.png) · [Quan hệ](../evidence/53/legal-relations-1440.png).
4. **AC3–4 · Đối chiếu và xác minh.** Cảnh báo mở đúng đoạn nguồn, báo thiếu tệp hoặc lệch nguyên văn. Đề xuất cơ cấu CC-04 dùng chung, có đơn vị, căn cứ và lịch sử. Xem trước chấp nhận cần căn cứ, bác bỏ cần lý do. Hủy trả về trạng thái ban đầu. Không sửa cây hay duyệt cả bản. [Thiếu nguồn](../evidence/53/legal-missing-source.png) · [Lệch nguyên văn](../evidence/53/legal-mismatch.png) · [Cơ cấu](../evidence/53/legal-review-1440.png).
5. **AC4 · Graph Release J6.** Cả hai vai trò dùng cùng danh sách, bộ lọc và chi tiết tại `#/legal/releases`. Đã thử Builder ở ba trạng thái, báo cáo đạt, lỗi, chưa kiểm, chọn mốc so sánh và đổi chiều. Chỉ GR-07 Verified mở được bước Verified → Approved. Writing, Failed, Active, Approved và Retired đều có lý do chặn. Hủy và F5 giữ nguyên GR-06 Active. [Danh sách](../evidence/53/legal-releases-390.png) · [Lỗi dựng](../evidence/53/legal-builder-failed.png) · [Chênh lệch](../evidence/53/legal-release-1440.png) · [Xem trước duyệt](../evidence/53/legal-approval.png).
6. **AC5 · Hàng đợi J5.** Một hàng đợi tại `#/legal/feedback`. `#/legal/feedback/waiting` lọc mục chờ, `#/legal/feedback/admin` lọc mục chuyển ADMIN để 54 dùng lại. Lượt chia sẻ chỉ có câu gốc, câu viết lại, trả lời, căn cứ, `release_id`, ghi chú. Không có hội thoại khác hoặc memory. Đã kiểm tra đủ bốn nhóm lỗi, người xử lý, trạng thái, lịch sử, ghi chú và xem thử chuyển đầu mối. Hủy hoặc F5 bỏ thay đổi. [Hàng đợi](../evidence/53/legal-queue-1440.png) · [Chi tiết](../evidence/53/legal-feedback-1440.png) · [Chuyển thử](../evidence/53/legal-handoff.png).

**AC6 · Phân quyền giao diện.** [USER bị chặn](../evidence/53/legal-user-denied.png) cả khi nhập tuyến sâu, không tải mô-đun Pháp chế. LEGAL_OFFICER dùng đủ sáu nhóm, không thấy lệnh kích hoạt, rollback, quản lý tài khoản hay cấu hình model. ADMIN dùng lại cùng màn hình. [Chế độ USER](../evidence/53/legal-admin-user-mode.png) ẩn cả hai khu vực, chặn truy cập trực tiếp, Back và F5 kể cả F5 hai lần từ Hỏi đáp. Thoát chế độ giữ email và vai trò. Cờ hiển thị trong `history.state` không thay quyền API.

#### Kiểm thử và giới hạn

- [Playwright Ticket 53](../../../client/tests/legal.spec.ts) trên Chromium headless qua `deploy/test-web.ps1`, Compose thử riêng. Đã kiểm tra từng phần theo chu trình đỏ → xanh → tái cấu trúc. Đạt 109/109 trong 4,1 phút, gồm 13 ca của 01, 9 của 02, 4 của 51, 63 của 52 và 20 của 53. [Hồi quy khung](../../../client/tests/shell.spec.ts) giữ kiểm tra màn chờ mặc định, thêm nhánh kiểm preview.
- [35 ảnh nghiệm thu](../evidence/53/) gồm 34 ảnh preview và 1 ảnh production. Kiểm tra Web ở 320×720, 390×844, 768×1024, 820×1180, 1024×768, 1440×900. Đo tràn ngang, giảm chuyển động, Tab, Enter, Escape, trả focus, tên hỗ trợ và kích thước điều hướng. Axe-core 4.14.1 chạy riêng 102 lượt kiểm trang/hộp thoại. Không phát hiện lỗi tương phản hay lỗi mới ở Pháp chế. Còn `label-content-name-mismatch` trên `.shell-account` thuộc 51. Chưa kiểm thủ công bằng trình đọc màn hình.
- Đã kiểm tra yêu cầu mạng trong từng ca của Ticket 53. Ngoài đăng nhập, đồng ý, làm mới phiên và các lệnh đọc sẵn có của 01–02, không có lệnh ghi hay gửi ra ngoài từ fixture. Thao tác mẫu không tải tệp thật, không chạy Builder, model hay embedding, không ghi PostgreSQL/Neo4j và không đổi release thật.
- Unit Node 15/15, pytest 54/54, TypeScript và Vite đạt. Hai cảnh báo `MODULE_LEVEL_DIRECTIVE` từ lucide-react. `npm audit` và `npm audit --omit=dev` đều 0 lỗ hổng. Không đổi hạn mức production.
- [Production mặc định](../evidence/53/production-default.png) tắt preview. Rà 23 tệp trong `client/dist` và 23 tệp trong `/srv` của image mới, không có chunk/tệp hay chuỗi nhận diện fixture. Trình duyệt ADMIN mở và tải lại 5 URL Pháp chế, kể cả tham số bật thử trên URL, vẫn thấy màn chờ. Đã kiểm tra thêm Tra cứu văn bản và 4/4 ca AppShell ở hạn mức mặc định 120/IP và 60/tài khoản mỗi 60 giây.
- Review độc lập theo `f3cd6bd` và tệp mới. **Standards** xử lý 2 Major, 2 Minor, 1 Informational. **Spec** xử lý 2 Major, 1 Minor. Hai hướng có phát hiện trùng nhau. Đã sửa liên kết nguồn, trạng thái xác minh, nhãn hộp thoại, giữ chế độ USER qua F5 và bố cục danh sách. Đã kiểm tra lại so sánh đảo chiều. Hai lượt rà mã độc lập xác nhận đã xử lý, không còn Blocking/Major hay P2 đã biết thuộc 53.
- Hai follow-up 51 về UUID hội thoại cũ (P2) và tên nút hồ sơ (P3) vẫn mở. Giữ nguyên B-05/B-06, metadata minh họa và quyền audit văn bản PROPOSED. Nghiệp vụ, tích hợp, phân quyền server và dữ liệu thật chờ 06–10, 12–13, 28, 33–37, 40–41, 47 và 50 theo tracker. Giao diện kích hoạt và rollback thuộc 54. Chưa nghiệm thu tích hợp API hoặc Builder.

### 13/12/2026 · Review độc lập cuối trước xuất bản (TDD RED → GREEN)

**UI Acceptance: PASS · Functional Acceptance: DEFERRED.** Không còn Blocking, Major hay P2 thuộc Ticket 53.

- **M1 (Major / P2 · [AppShell.tsx](../../../client/src/app/AppShell.tsx)):** Trước sửa, `useLayoutEffect` đồng bộ `history.state.viewAsUser` chạy trước `useChat`. Khi ADMIN đã có hội thoại đang mở (`active`), vào chế độ USER rồi đi qua `/#/legal/...` → `Về Hỏi đáp` hoặc `Tài khoản` → `Xem lịch sử hội thoại` → `Hỏi đáp`, `useChat` gọi `select(active)` ghi đè mất `viewAsUser: true` mà không gây re-render, khiến F5 làm rớt chế độ USER. **RED:** tái hiện thất bại trên ca mới trong [shell.spec.ts](../../../client/tests/shell.spec.ts) (`ADMIN giữ chế độ USER sau F5 khi quay về Hỏi đáp đang có hội thoại`). **GREEN:** chuyển đồng bộ `syncUserModeState` sang `useEffect` sau `useChat` cùng `onPopState` qua `queueMicrotask` có cờ `mounted` khi unmount, dọn `viewAsUser` thừa khi `!userMode`.
- **m1–m2 (Minor · [Legal.tsx](../../../client/src/legal/Legal.tsx)):** Trước sửa, tuyến `#/legal//documents` (`section === "" && key !== undefined`) rơi về Tổng quan và tuyến không hợp lệ vẫn gắn `aria-current="page"` trên tab phụ. **RED:** tái hiện thất bại trong [legal.spec.ts](../../../client/tests/legal.spec.ts). **GREEN:** bổ sung điều kiện `section === "" && key !== undefined` vào `invalid` và chỉ gắn `aria-current="page"` khi `!invalid`.
- **m3 (Minor · [AppShell.tsx](../../../client/src/app/AppShell.tsx)):** Bọc fallback `<Suspense>` và lỗi lazy-load `Legal` trong `.shell-page > .shell-card` và thêm `type="button"` đồng nhất với các màn hình khác của khung.
- **m4 (Minor · [Relations.tsx](../../../client/src/legal/Relations.tsx)):** Mở rộng khóa danh sách quan hệ thành `${item.from.key}-${item.type}-${item.to?.key ?? "missing"}-${item.basis}` tránh trùng khóa khi cùng nguồn và loại quan hệ.
- **Phân biệt lỗi môi trường test:** Tệp `test-results/.last-run.json` ở gốc repo phát sinh từ lệnh chạy Playwright ngoài `client/` trước đó (lỗi môi trường `failedTests: []`, không phải lỗi ứng dụng), không được stage.
- **Minor còn lại ghi nhận minh bạch:** (1) [Documents.tsx](../../../client/src/legal/Documents.tsx) dòng 44 và [Review.tsx](../../../client/src/legal/Review.tsx) dòng 80 còn giữ chuỗi/khóa fixture minh họa (`Quy chế phòng hội thảo`, `check.key === "lech"`) thay vì tách toàn bộ sang `legal.sample.ts`; (2) `.legal-warning` trong [legal.css](../../../client/src/legal/legal.css) dùng nhãn highlight nội dòng thay vì pill badge như `.state-badge` (vẫn đạt tương phản AAA); (3) một số nút trong `client/src/legal/*.tsx` chưa ghi tường minh `type="button"` (không nằm trong `<form>`); (4) giữ nguyên 2 follow-up của Ticket 51 (`label-content-name-mismatch` trên `.shell-account`, UUID cũ trong `history.state.conversation`).
- **Kiểm thử cuối sau sửa:** Unit Node **15/15** (`navigation.unit.ts` 5/5, `sessionViews.test.ts` 10/10); `uv run --frozen pytest -q --tb=short` **54/54** (65,74s); Playwright qua `deploy/test-web.ps1` (Compose thử riêng) **110/110** trong 4,2 phút (01: 13/13, 02: 9/9, 51: 5/5, 52: 63/63, 53: 20/20); `tsc --noEmit` đạt; Vite production build mặc định (23 tệp, 0 dấu vết fixture, còn 2 cảnh báo `MODULE_LEVEL_DIRECTIVE` của `lucide-react`); `npm audit` và `npm audit --omit=dev` **0 lỗ hổng**; `git diff --check` đạt. Không đổi hạn mức production, không sửa Backend, dataset hay Ticket 51/52/54/55.

### 13/12/2026 · Review độc lập cuối cùng trước khi xuất bản trên `codex/ui-53-legal-officer`

**Kết luận xuất bản: ĐẠT.** 0 Blocking, 0 Major, 0 P2 còn lại thuộc Ticket 53. **UI Acceptance: PASS** (6/6 tiêu chí, 6/6 nhóm). **Functional Acceptance: DEFERRED**.

- **Phát hiện đã sửa theo TDD (đỏ → xanh):**
  - **Major/P2 (Standards & Spec AC6 · `AppShell.tsx`):** Trước sửa, `useLayoutEffect` đồng bộ `viewAsUser` chạy trước `useEffect` của `useChat` ([Chat.tsx](../../../client/src/chat/Chat.tsx)). Khi ADMIN đã có hội thoại `active`, bật chế độ USER, mở tuyến không chứa `conversation` (vd `#/legal/feedback/PH-101` bị chặn rồi bấm **Về Hỏi đáp**, hoặc **Tài khoản → Xem lịch sử hội thoại → Hỏi đáp**) và nhấn `F5`, `Chat.tsx` gọi `select(active)` xóa `viewAsUser` khỏi `history.state` mà không kích hoạt re-render, khiến ADMIN mất chế độ USER sau `F5`. Đã tái hiện đỏ trong [shell.spec.ts](../../../client/tests/shell.spec.ts), sửa bằng `useEffect` đặt sau `useChat` kèm `queueMicrotask` có cờ `mounted` trên `popstate`, và dọn cờ `viewAsUser` cũ khi không ở chế độ USER.
  - **Minor m1 (`AppShell.tsx`):** Bọc `Suspense` fallback và error fallback của `Legal` trong `.shell-page > .shell-card` và thêm `type="button"` cho nút `Thử lại`.
  - **Minor m2 (`Legal.tsx`):** Chặn tuyến `#/legal//...` (`section === "" && key !== undefined`) rơi nhầm vào Tổng quan và bỏ `aria-current="page"` trên thanh điều hướng phụ khi tuyến không hợp lệ; bổ sung kiểm tra đỏ → xanh trong [legal.spec.ts](../../../client/tests/legal.spec.ts).
  - **Minor m3 (`Relations.tsx`):** Đổi React `key` sang tổ hợp nguồn–loại–đích–căn cứ tránh trùng khi mở rộng dữ liệu.
  - **Minor m4:** Chuẩn hóa line ending LF cho `legal.css`, `legal.sample.ts` và `legal.spec.ts`.
- **Minor / Informational còn lại (ghi nhận minh bạch, không chặn xuất bản):**
  - **Minor m5 (`legal.css`):** `.legal summary` nhận `display: inline-flex` từ rule gộp dòng 125 rồi ghi đè thành `display: list-item` ở dòng 132 (vô hại nhưng dư thừa); `.legal-warning` dùng nền vàng chữ đậm nội tuyến, chưa đồng bộ padding/bo góc với `.state-badge`.
  - **Informational i1–i2:** `Documents.tsx` lọc chuỗi bằng `.toLowerCase()` thay vì `.toLocaleLowerCase("vi")`; một số nhánh hiển thị mẫu gắn theo khóa/chuỗi fixture (`check.key === "lech"`, `doc.status === "Đã sửa, chưa phát hành"`), sẽ chuyển sang mã trạng thái API khi tích hợp ở 33–35.
- **Kiểm thử cuối sau sửa (SHA sẵn sàng commit):**
  - Unit test Node: **15/15** (`navigation.unit.ts` 5/5, `sessionViews.test.ts` 10/10).
  - Pytest: **54/54** (60,85s).
  - Playwright qua Docker Compose (`deploy/test-web.ps1`, `VITE_UI_PREVIEW=1`): **110/110** (4,2 phút — 01: 13, 02: 9, 51: 5 gồm ca hồi quy P2 mới, 52: 63, 53: 20).
  - Production mặc định (`VITE_UI_PREVIEW=0`, hạn mức mặc định 120/IP, 60/tài khoản): TypeScript và Vite build đạt; `client/dist` và `/srv` trong container `proxy` có đúng **23 tệp**, **0 chuỗi/chunk fixture**; `shell.spec.ts` đạt **5/5**.
  - Accessibility `axe-core` 4.14.1: **36 lượt quét** (13 trang/tuyến gồm tuyến lỗi + 5 hộp thoại × 1440px và 390px), **0 vi phạm mới** (chỉ còn 13 lần ghi nhận lỗi sẵn có `label-content-name-mismatch` trên `.shell-account` thuộc Ticket 51).
  - `npm audit` và `npm audit --omit=dev`: **0 lỗ hổng**. `git diff --check`: sạch.

### 14/12/2026 · Kiểm lại trong bản tổng nghiệm thu UI First

**UI Acceptance PASS** · 6/6 tiêu chí, 6/6 nhóm, pháp chế 20/20. Kiểm phân quyền UI, cùng đề xuất CC-04 với 54, duy nhất hàng đợi J5 và trang Graph Release J6. Chỉ dùng mẫu, không chạy Builder hoặc ghi nghiệp vụ. [Báo cáo chung](../reviews/ui-first-final-acceptance.md) ghi kết quả sau [sửa P2/P3 của 51](51-khung-ung-dung-va-dieu-huong.md#follow-up-51). Functional Acceptance của phần chưa tích hợp DEFERRED.
