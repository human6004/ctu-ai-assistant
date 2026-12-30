# 55: Giao diện Mobile

Status: done

Blocked by: 51, 52

Giai đoạn: UI First · [Quy ước UI-only](../README.md#ui-only)

User story: 2–5, 41, 42, 44–46, 63, 70, 87

## Mục tiêu

Trên điện thoại, người dùng có thể soạn câu hỏi, đọc hội thoại, tra cứu và mở căn cứ mà không bị bàn phím hoặc vùng khuyết màn hình che thao tác.

## Phạm vi

Chuẩn bị giao diện React + TypeScript dùng chung cho Web và WebView Android qua Capacitor theo [TECH_STACK §6–7](../../../docs/TECH_STACK.md). Tái sử dụng khung [51](51-khung-ung-dung-va-dieu-huong.md), màn hình và fixture [52](52-ui-user.md), chat [02](02-hoi-dap-dau-tien.md). Phân biệt kênh Mobile với cửa sổ Web thu hẹp.

## Thành phần giao diện

- Điều hướng màn hình nhỏ, danh sách hội thoại, lối vào tài khoản, tiêu đề, luồng tin nhắn và tiến trình.
- Ô soạn câu hỏi (composer), nút gửi và vùng cuộn. Tận dụng ngăn kéo, ô nhập tự giãn, `dvh` và safe area trong [chat.css](../../../client/src/chat/chat.css).
- Bộ lọc, kết quả, chi tiết văn bản, thẻ trích dẫn, màn hình đọc nguyên văn và thao tác quay lại.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 55 bố cục Mobile |
| Backend/Domain Owner | 01 và 02 có sẵn |
| Integration Owner | 30 APK, 39 liên thông |
| Acceptance Owner | 55 · Web cảm ứng + hồi quy S1, tách bằng chứng APK |
| Dữ liệu và điều kiện kiểm | UI · mô phỏng kênh và thao tác chạm, 01–02 khi có. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [51](51-khung-ung-dung-va-dieu-huong.md), [52](52-ui-user.md).
- Không có ticket phụ thuộc trực tiếp.
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [01](01-dang-nhap-web.md), [02](02-hoi-dap-dau-tien.md), [04](04-noi-lai-va-huy.md), [11](11-tra-truc-tiep-co-trich-dan.md), [19](19-hoi-lam-ro-va-tiep-tuc.md), [22](22-lich-su-va-xuat-hoi-thoai.md), [24](24-ghi-nho-va-xoa-giua-hoi-thoai.md), [25](25-xoa-hoi-thoai-va-checkpoint.md), [28](28-phan-hoi-va-tim-lai-can-cu.md), [29](29-cap-va-quan-ly-tai-khoan.md), [30](30-hoi-dap-tren-apk.md), [32](32-tra-cuu-va-mo-nguon.md), [39](39-dong-bo-web-android.md), [47](47-kiem-tra-quyen-va-an-toan.md), [50](50-doi-chieu-nghiep-vu-tren-tap-that.md).

55 đã dùng khung 51 và giao diện USER của 52 từ `e214bb0`. [Tổng nghiệm thu](../reviews/ui-first-final-acceptance.md) kiểm lại sau sửa P2/P3 của 51, gồm safe area, chạm, bàn phím, vị trí đọc và điều hướng. Biểu mẫu địa chỉ chỉ là đề xuất. 30 quyết định cấu hình thực tế và kiểm APK, 39 kiểm liên thông. Functional Acceptance của phần chưa tích hợp vẫn DEFERRED.

### Phạm vi UI đã duyệt

| Nhóm | Màn hình và tương tác | Tích hợp sau UI |
|---|---|---|
| Kênh và điều hướng | Cả ba vai trò vào được Chat, Lịch sử, Tra cứu và Tài khoản trên Mobile. Không hiện pháp chế và quản trị. Web hẹp vẫn theo quyền Web. Kiểm mở drawer, chọn hội thoại, quay lại và tải lại. | 30 xác định kênh và đóng gói APK. 39 kiểm cùng tài khoản hai chiều. |
| Ô nhập, bàn phím và vùng đọc | Tiếng Việt nhiều dòng, không gửi khi đang ghép dấu. Thử đang tạo, đang gửi, chờ, mất mạng, chưa xác nhận, tải lại, làm rõ và thao tác dừng mẫu. Xoay máy, mở và đóng bàn phím giữ nháp, không che nút gửi hay tin cuối. Hồi quy một lần gửi bằng 02. | 04 vòng đời run. 19 tiếp tục. 39 theo dõi cùng run trên kênh kia. |
| Đọc và tra cứu | Tái sử dụng toàn bộ tình huống trả lời của 52, kể cả nhiều vế, phần thiếu, xung đột, hướng dẫn liên hệ, quy trình và Form. Chạm thẻ, đọc nguyên văn, đổi ngày độc lập, quay lại đúng vị trí đọc và đủ bộ lọc. Kiểm cả thiếu nguồn và lỗi. | 11, 16–21, 26, 27 cung cấp kết quả. 32 nối tra cứu và nguồn. |
| Lịch sử, hồ sơ, memory và Feedback | Thử thao tác cá nhân trong [§6.5](../reviews/ticket-ownership-audit.md#ui-52) bằng cảm ứng. Hộp thoại dài vẫn đọc được nội dung chia sẻ, mở bàn phím vẫn thấy cách hủy, không giữ ghi chú của lượt khác. Không lập kho đồng bộ riêng. | 22, 24, 25, 28, 29 nối chức năng. 39 kiểm trên APK và Web. |
| Địa chỉ Backend nếu dùng biểu mẫu | Chỉ đề xuất vị trí và trạng thái nhập thử, địa chỉ không hợp lệ hoặc không kết nối được. FR-US-07 yêu cầu cấu hình được, chưa chốt có màn hình riêng. Không đổi đích thật hay xử lý token native trong 55. | 30 chọn cách cấu hình, quản lý phiên native và kiểm đổi đích. |

### Hai mức nghiệm thu

**UI Acceptance.** Kiểm từng nhóm trên trình duyệt với fixture cô lập có nhãn, tách hồi quy 01–02. Ghi vai trò, kênh, kích thước, responsive, trạng thái, tương tác, điều hướng, bàn phím, focus và nhãn hỗ trợ. Kiểm mạng và bản build mặc định. Không ghi thật từ mẫu, không báo thành công giả, không xây Backend, API, DB, Builder hoặc chạy model thật cho fixture.

**Functional Acceptance.** Ticket chức năng nối API và cơ sở dữ liệu thật, kiểm quyền, nghiệp vụ, AI/KG khi áp dụng, lỗi, đọc lại và liên thông qua các seam gốc. Ghi bằng chứng riêng theo [quy ước](../README.md#acceptance). UI đạt không đóng phần chức năng.

## Tiêu chí nghiệm thu

- [x] Trên giao diện Mobile, cả ba vai trò vào được hỏi đáp, lịch sử, tra cứu và tài khoản. Không hiện khu vực pháp chế hoặc quản trị. Thu hẹp cửa sổ Web vẫn giữ điều hướng Web theo vai trò.
- [x] Mở và đóng danh sách bằng thao tác chạm, chọn hội thoại cũ, bắt đầu hội thoại mới và tải lại đúng hội thoại đã chọn. Tiêu đề dài và tin nhắn dài không làm trang cuộn ngang.
- [x] Nhập tiếng Việt nhiều dòng, không gửi khi đang ghép dấu. Ô nhập tự giãn có giới hạn, vẫn cuộn được nội dung. Khi bàn phím mở, đóng hoặc đổi hướng, không mất bản nháp. Ô nhập, nút gửi và tin cuối khi cuộn xuống đáy không bị che bởi bàn phím hay safe area.
- [x] Gửi một câu hỏi qua luồng 02 chỉ tạo một lượt. Thấy tiến trình, đọc được kết quả và xử lý mất kết nối bằng tải lại lịch sử. Không tự gửi lại hoặc thay kết quả bằng dữ liệu mẫu.
- [x] Tìm văn bản mẫu, mở chi tiết rồi quay lại đúng bộ lọc. Chạm trích dẫn mẫu mở đúng nguyên văn và phiên bản, quay lại đúng vị trí đọc trong hội thoại. Phân biệt đang tải, trống, lỗi và thiếu nguồn.
- [x] Kiểm ở 320 × 640, 390 × 844 và 844 × 390. Chạm được nút mở menu, quay lại, gửi và đóng màn hình chi tiết. Không có nội dung chồng lấn hoặc thao tác nằm ngoài vùng nhìn thấy.

## Seam kiểm thử

Kiểm trên trình duyệt bằng chế độ cảm ứng và các kích thước trên. Mô phỏng vùng nhìn thấy thu hẹp khi bật bàn phím và khoảng chừa mép khác 0. Dùng [chat.spec.ts](../../../client/tests/chat.spec.ts) để hồi quy Seam 1 của 02. Thử tra cứu bằng fixture riêng của 52. Ghi rõ phần mô phỏng trong Comments, tách khỏi bằng chứng trên thiết bị Android.

## Ngoài phạm vi

Không tạo ứng dụng hay luồng chat riêng. Đóng gói APK, cấu hình địa chỉ Backend, plugin Capacitor và lưu token native thuộc [30](30-hoi-dap-tren-apk.md). Đồng bộ Web–Android thật thuộc [39](39-dong-bo-web-android.md). Không thay phiên Web hay tích hợp nguồn thật.

## Comments

- **UI Acceptance:** PASS (đạt 6/6 tiêu chí gốc, đối chiếu đủ 5 nhóm UI đã duyệt, không còn Blocking/Major/P2 thuộc phạm vi 55, bản build production mặc định không chứa fixture hay lối bật preview).
- **Functional Acceptance:** DEFERRED (chờ tích hợp các ticket chức năng 04, 11, 16–22, 24–30, 32, 39, 47, 50; không đóng phần chức năng từ nghiệm thu UI).
- **Android APK Acceptance:** chưa kiểm, thuộc Ticket 30 (đóng gói APK, cấu hình địa chỉ Backend thật, plugin Capacitor, lưu token native) và Ticket 39 (đồng bộ hai chiều Web–Android trên cùng tài khoản).
- **Nhánh và base:** `codex/ui-55-mobile` (worktree riêng từ `origin/master` `e214bb020025d165fcda5feddfc5b41c39d97a42`).

### Kiến trúc dùng chung và 5 nhóm UI

- Tái sử dụng trực tiếp một ứng dụng React + TypeScript hiện có (`AppShell` 51, toàn bộ giao diện USER 52, Chat REST/SSE 02, xác thực 01, `uiPreview`, `StateView`, `PreviewDialog`, logo CTU, Be Vietnam Pro, `tokens.css`); không nhân bản component Web, không tạo luồng chat hoặc kho lưu hội thoại riêng, không cài Capacitor/APK.
- **Nhóm 1 — Kênh và điều hướng:** `client/src/app/channel.ts` tách kênh `web | mobile` độc lập với chiều rộng màn hình qua seam cho Ticket 30 (`window.Capacitor.isNativePlatform()` / `getPlatform()`, `VITE_APP_CHANNEL`), kèm lối mô phỏng `?channel=mobile` cô lập chỉ tồn tại khi `uiPreview` bật (tree-shaken hoàn toàn khỏi production). `navigation.ts` và `AppShell.tsx` chỉ mở 4 tuyến cá nhân (`#/chat`, `#/history`, `#/documents`, `#/account`) cho cả `USER`, `LEGAL_OFFICER`, `ADMIN` trên Mobile; ẩn thanh chuyển chế độ USER của ADMIN; chặn truy cập trực tiếp `#/legal*`, `#/admin*` (`reason: "channel"` / `"role"`) và không tải chunk `Legal`/`Admin`; Web thu hẹp (`390×844`, `320×640`) vẫn giữ nguyên kênh `web` và điều hướng theo vai trò.
- **Nhóm 2 — Ô nhập, bàn phím và vùng đọc:** `client/index.html` (`viewport-fit=cover, interactive-widget=resizes-content`), `tokens.css` (`--safe-top/right/bottom/left`), `client/src/app/viewport.ts` (`computeViewportMetrics`, `bindVisualViewport` cập nhật `--app-height`, `--app-offset-top`, `data-keyboard="open"`), `Chat.tsx` (chặn Enter khi IME composition `isComposing || composingRef || keyCode === 229` kèm reset `onBlur`; giữ vị trí đọc theo `conversation_id` trong RAM, xóa sạch khi đổi `user.id`, tự cuộn đáy khi đang ghim đáy và `ResizeObserver` khi viewport thay đổi). Không lưu bản nháp vào `localStorage`, `sessionStorage` hay `history.state`. Giữ nguyên Session/Viewing/Send Operation State của 52 và luồng gửi thật 02.
- **Nhóm 3 — Đọc kết quả và tra cứu:** Tái sử dụng toàn bộ 12 trạng thái câu trả lời mẫu của 52 (`ANSWERED`, `PARTIAL`, `CLARIFY`, `ABSTAINED`, `UNAVAILABLE`, nhiều vế, xung đột, điều kiện áp dụng, liên hệ, quy trình/hồ sơ/biểu mẫu). `Documents.tsx` lưu vị trí cuộn `.shell-page` trong RAM theo tuyến chuẩn hóa để quay lại đúng vị trí đọc sau khi chạm trích dẫn, giữ đủ 5 bộ lọc và giữ ngày xét hiệu lực độc lập giữa kết quả tra cứu với chi tiết/trích dẫn. Kiểm đủ đang tải, trống, lỗi và thiếu nguồn (`03/HD-MẪU`).
- **Nhóm 4 — Lịch sử, hồ sơ, memory và Feedback:** Tái sử dụng `HistoryPage`, `Account`, `SettingsPreview`, `FeedbackDialog`, `PreviewDialog`. Khi bàn phím mở, hộp thoại `.preview-dialog` và `.settings` ghim trong vùng nhìn thấy phía trên bàn phím, phần nội dung cuộn độc lập, nút `Hủy` đạt chuẩn chạm `>= 44×44px` và trả focus đúng về nút mở; không lưu ghi chú giữa các lượt, không ghép nhầm cặp hỏi–đáp, không lộ dữ liệu khi đăng xuất/đổi tài khoản, không phát sinh yêu cầu ghi thật từ fixture.
- **Nhóm 5 — Địa chỉ Backend (FR-US-07, có điều kiện):** Quyết định **không tạo màn hình riêng** vì FR-US-07 chưa chốt cấu trúc màn hình và toàn bộ cấu hình thật/token native thuộc Ticket 30. Bổ sung thẻ minh họa gọn `client/src/account/BackendUrlPreview.tsx` trong trang `Tài khoản` (`#/account`) chỉ hiển thị khi `uiPreview && channel === "mobile"`, gắn nhãn `Dữ liệu mẫu · Đề xuất vị trí`, kiểm hợp lệ `https://` (chặn URL thiếu `https://` hoặc chứa `user:pass@`), trạng thái `Chưa kết nối` / `Lỗi kết nối mẫu`, nút `Hủy chỉnh sửa` khôi phục và trả focus, nút `Áp dụng địa chỉ` bị vô hiệu hóa, `0` request mạng, bị tree-shake hoàn toàn ở bản production.

### Lần kiểm trước review cuối (139 ca Playwright)

- **TDD & Review độc lập (Standards + Spec):** Hoàn tất đối chiếu hai trục trên toàn bộ diff từ `e214bb0`. Hai phát hiện thuộc phạm vi 55 đã sửa theo TDD Red → Green: (1) `Chat.tsx` bổ sung `onBlur` reset `composingRef` tránh kẹt chặn Enter khi IME bị ngắt ngang không phát `compositionend`; (2) `BackendUrlPreview.tsx` từ chối URL chứa thông tin đăng nhập nhúng (`user:pass@`). Không còn Blocking/Major/P2 thuộc 55.
- **Node unit tests:** `19/19 PASS` (baseline `15/15` + 4 test mới trong `navigation.unit.ts`, `mobile.unit.ts`).
- **Pytest (Backend/API):** `54/54 PASS` (`59.55s`, không đổi RBAC hay hạn mức).
- **Playwright toàn hệ thống (`deploy/test-web.ps1`, `VITE_UI_PREVIEW=1`):** `139/139 PASS` (`5.3m`) — 01 (`13`), 02 (`9`), 51 (`5`), 52 (`63`), 53 (`20`), 54 (`19`), 55 (`10` ca trong `client/tests/mobile.spec.ts` gồm đối chiếu Web hẹp và 9 ca touch Mobile). Hồi quy Web đủ các mốc `768px`, `820px`, `1024px`, `1440px` và Web hẹp `390px`/`320px`.
- **Accessibility (`axe-core` 4.14.1):** `30` lượt quét trên `10` màn hình/hộp thoại Mobile × `3` kích thước (`320×640`, `390×844`, `844×390`) → `0` vi phạm mới (`2` ghi nhận trùng follow-up P3 có sẵn của Ticket 51: `label-content-name-mismatch` trên `.drawer-profile` tại `320×640` và `390×844`; `0` lỗi trên `.shell-account` bản Mobile).
- **TypeScript, Vite build, npm audit, git diff:** `tsc --noEmit` đạt; Vite production build mặc định (`VITE_UI_PREVIEW` không đặt) đạt trong `233ms` (`23` tệp, `0` chunk fixture); `npm audit` và `npm audit --omit=dev` báo `0 vulnerabilities`; `git diff --check` sạch.
- **Production Docker image (`VITE_UI_PREVIEW=0`, `IP_LIMIT=120`, `ACCOUNT_LIMIT=60`):** SHA-256 `client/dist` (`23` tệp) khớp container `/srv` (`23` tệp, `0` sai khác); quét rò rỉ fixture và `?channel=mobile`/`parsePreviewChannel`/`BackendUrlPreview` trên `/srv` → `0` khớp; kiểm trình duyệt production xác nhận `?channel=mobile&VITE_UI_PREVIEW=1` bị bỏ qua trên Web, seam `window.Capacitor` kích hoạt đúng kênh Mobile chỉ tải `1` bundle JS và `0` fixture; `tests/shell.spec.ts` đạt `5/5` (`16.1s`).

### Phạm vi mô phỏng trình duyệt và giới hạn chưa kiểm trên Android thật

- Tất cả bằng chứng của Ticket 55 là **mô phỏng trên Chromium Playwright** (touch emulation `hasTouch/isMobile`, giả lập `window.Capacitor` và `?channel=mobile`, giả lập bàn phím bằng thu hẹp `visualViewport` và `dvh`, giả lập safe area qua biến CSS `--safe-top/right/bottom/left`, giả lập IME bằng `CompositionEvent` và Chromium CDP `Input.imeSetComposition`).
- **Chưa kiểm trên thiết bị Android thật:** bàn phím mềm Android (Gboard/Laban Key/Samsung Keyboard), WebView Android, Capacitor native bridge/plugins, safe area phần cứng thật và đóng gói APK thuộc Ticket 30 và Ticket 39.
- **Các follow-up đã biết giữ riêng (không tuyên bố hoàn tất toàn bộ UI First):** Ticket 51 P2 (UUID hội thoại trong `history.state.conversation`), Ticket 51 P3 (tên hỗ trợ của `.shell-account`/`.drawer-profile`), Ticket 01 (`F5` đúng lúc xoay refresh token có thể yêu cầu đăng nhập lại). Các mục này không cản trực tiếp 6 tiêu chí nghiệm thu của Ticket 55.

### Review độc lập và nghiệm thu cuối ngày 14/12/2026

Đã rà toàn bộ diff từ `e214bb0`, kể cả 5 tệp mã và kiểm thử mới cùng 15 ảnh. Đối chiếu 01, 02, 04, 29, 30, 39, 51–54 và [phân công §6.5, §6.8, §6.9, §7](../reviews/ticket-ownership-audit.md#ui-55). Hai trục đã rà lại sau sửa. Kết quả dưới đây thay cho số liệu lần kiểm trước.

**Standards.** Đã bổ sung bằng chứng cảm ứng, Tab, Escape, trả focus và kiểm lưu trữ. Đã sửa phần bố cục vượt vùng nhìn, kiểm lại cách ly trạng thái và nhập URL mẫu. Còn một nhận xét Minor về CSS lặp giữa màn hình thấp và bàn phím mở trong `user.css`. Giữ nguyên để tránh refactor ngoài phạm vi.

**Spec.** Tái hiện lỗi bằng Playwright trên Compose riêng, chạy test đỏ trước khi sửa. Năm ca trọng tâm trong [mobile.spec.ts](../../../client/tests/mobile.spec.ts) đạt 5/5 sau sửa. Giữ nguyên các assertion cũ.

- **Major · IME.** Gọi `requestSubmit()` trong lúc ghép dấu từng tạo một POST. Chặn ở form và ghi nhận trạng thái trước khi chạm Gửi làm ô nhập mất focus. Kiểm Enter, mã 229, blur khi thiếu `compositionend`, nhập nhiều dòng và chạm lần nữa khi đã kết thúc IME.
- **Major · Bàn phím ngang.** Mất SSE ở 844×390, vùng nhìn cao 220 px, mép dưới nút Gửi từng ở 263 px. Thu gọn composer theo chiều cao vùng chat, giữ khoảng chừa hai bên và dưới. Đã kiểm tin cuối, nút Gửi và điều hướng.
- **P2 · Nháp và vị trí đọc.** Đổi A → B → A từng mất cả hai nháp và nhảy từ 115 xuống 920 px. Giữ nháp chưa gửi và vị trí đọc theo `conversation_id` trong RAM của phiên. Khi gửi, tách nội dung khỏi cache nháp. F5, đổi người hoặc đăng nhập lại cùng người không khôi phục nháp cũ. Giữ riêng trạng thái phiên, màn hình đang xem và thao tác gửi. Không tự gửi lại POST khi mất 201/202 hoặc SSE.
- **P2 · Vùng nhìn và Feedback.** Ô Ghi chú từng bị che hoàn toàn ở chiều cao 380 px. Với `offsetTop` 100 hoặc 350 px, menu, ngăn kéo và hộp thoại có thể nằm ngoài vùng nhìn. Kiểm lại trường đang nhập, nút Hủy và vùng chạm nút Đóng tách khỏi nội dung cuộn ở 220/300 px, kể cả safe area dưới 21 px.
- **Bằng chứng còn thiếu.** Đã kiểm đủ 12 tình huống, ba lựa chọn liên hệ, lọc và hủy đổi tên/xuất/xóa, sửa thử hồ sơ, chọn từng mục hoặc toàn bộ memory, loại phản hồi, ba kết quả tìm lại và bỏ ghi chú khi chuyển lượt. Không ghép câu trả lời lẻ với lượt khác.
- **Minor · Địa chỉ mẫu.** Từ chối cả URL chứa thông tin đăng nhập lẫn dạng thiếu `//` sau `https:`. Không gửi yêu cầu tới các địa chỉ nhập thử, không đổi đích hoặc cấu hình phiên. Ticket 30 giữ quyền quyết định cấu hình thật.

**Kết quả kiểm thử trên bản cuối**

- Node 19/19, pytest 54/54 (64,08 giây), Ruff và mypy đạt. TypeScript `tsc --noEmit`, Vite production và `git diff --check` đạt. Hai cảnh báo `use client` từ `lucide-react` cũng có ở base. `npm audit` và `npm audit --omit=dev` đều báo 0 lỗ hổng.
- `deploy/test-web.ps1` trên Compose mới với `VITE_UI_PREVIEW=1` đạt **143/143** trong 5 phút. Gồm 01 (13), 02 (9), 51 (5), 52 (63), 53 (20), 54 (19), 55 (14). Hồi quy thật trên API thử 01–02 xác nhận một POST tin cho một lần gửi, tiến trình và đọc lại khi mất kết nối. ADMIN giữ chế độ USER sau F5. Tra cứu mẫu giữ năm bộ lọc, nguyên văn, phiên bản, vị trí đọc và ngày trích dẫn gốc.
- Chromium 160.0.8195.19 qua Playwright. Mobile 320×640, 390×844 và 844×390. Web hẹp 320/390 px và Web 768/820/1024/1440 px. Cả ba vai trò dùng bốn khu vực cá nhân trên Mobile. Không tải chunk Legal/Admin. Kênh chỉ giới hạn giao diện, RBAC giữ ở server.
- Axe-core 4.14.1 sau khi hiệu ứng kết thúc, 36 lượt Mobile và 6 lượt Web. Không có vi phạm mới. Tám lần ghi nhận `label-content-name-mismatch` đã có ở 51, gồm 2 trên Mobile và 6 trên Web. So sánh trực tiếp với client dựng từ base.
- Docker production cục bộ với `VITE_UI_PREVIEW=0`, hạn mức mặc định 120/IP và 60/tài khoản. SHA-256 khớp 23/23 tệp giữa `client/dist` và `/srv`. Không có fixture hay lối bật preview. `.page[data-channel=mobile]` chỉ là selector CSS, `previewChannel` nhận `undefined`. Web bỏ qua `?channel=mobile&VITE_UI_PREVIEW=1`. Bridge Capacitor mô phỏng chỉ tải một bundle JS. Hồi quy production `shell.spec.ts` 5/5. Bản dựng riêng `VITE_APP_CHANNEL=mobile` ở 1440 px giữ kênh Mobile khi có `?channel=web` và yêu cầu đăng nhập khi mô phỏng 401.
- **Informational · 01 và 51.** Cùng kịch bản trên base và bản cuối đều còn UUID cũ ở mục Lịch sử khi đổi tài khoản rồi Back/F5. Không thấy nháp hoặc tin của chủ cũ. Mô phỏng mất phản hồi xoay cookie trước khi nhận `Set-Cookie` cho cùng kết quả 200 rồi 401, yêu cầu đăng nhập lại. Giữ riêng cùng lỗi tên hỗ trợ của 51. Không thấy mức độ tăng thêm do 55.

**UI Acceptance: PASS** · 6/6 tiêu chí gốc và 5/5 nhóm giao diện. Không còn Blocking, Major hoặc P2 thuộc 55.

**Functional Acceptance: DEFERRED** · Chờ tích hợp và kiểm lại trên các ticket chức năng.

**Android APK Acceptance: chưa kiểm** · Thuộc 30 và 39. Chưa kiểm thiết bị Android, bàn phím Android hoặc WebView thật.

### Bằng chứng hình ảnh (`.scratch/ctu-ai-assistant-mvp/evidence/55/`)

- Kênh & điều hướng: [mobile-web-narrow-admin-390.png](../evidence/55/mobile-web-narrow-admin-390.png), [mobile-drawer-390.png](../evidence/55/mobile-drawer-390.png), [mobile-denied-admin-390.png](../evidence/55/mobile-denied-admin-390.png), [mobile-production-default-390.png](../evidence/55/mobile-production-default-390.png).
- Chat dọc & ngang (`320×640`, `390×844`, `844×390`): [mobile-chat-320.png](../evidence/55/mobile-chat-320.png), [mobile-chat-390.png](../evidence/55/mobile-chat-390.png), [mobile-chat-844x390.png](../evidence/55/mobile-chat-844x390.png).
- Mô phỏng bàn phím & safe area: [mobile-safe-area-390.png](../evidence/55/mobile-safe-area-390.png), [mobile-keyboard-390.png](../evidence/55/mobile-keyboard-390.png), [mobile-safe-area-844x390.png](../evidence/55/mobile-safe-area-844x390.png), [mobile-feedback-keyboard-390.png](../evidence/55/mobile-feedback-keyboard-390.png).
- Tra cứu, trích dẫn, tài khoản & đề xuất địa chỉ Backend: [mobile-documents-390.png](../evidence/55/mobile-documents-390.png), [mobile-detail-390.png](../evidence/55/mobile-detail-390.png), [mobile-citation-844x390.png](../evidence/55/mobile-citation-844x390.png), [mobile-account-390.png](../evidence/55/mobile-account-390.png).

### 14/12/2026 · Kiểm lại trong bản tổng nghiệm thu UI First

**UI Acceptance PASS** · 6/6 tiêu chí, 5/5 nhóm, Mobile và Web hẹp 14/14. Kiểm ba vai trò, Back/Forward/F5, chạm, IME, safe area và tên nút hồ sơ ở 320×640, 390×844, 844×390. [Mất phản hồi refresh khi F5](01-dang-nhap-web.md#refresh-f5) đã được tác giả chấp nhận là giới hạn trải nghiệm, còn mở để đánh giá ở 29. Android APK Acceptance chưa kiểm. [Báo cáo chung](../reviews/ui-first-final-acceptance.md) ghi kết quả sau [sửa P2/P3 của 51](51-khung-ung-dung-va-dieu-huong.md#follow-up-51). Functional Acceptance của phần chưa tích hợp DEFERRED.
