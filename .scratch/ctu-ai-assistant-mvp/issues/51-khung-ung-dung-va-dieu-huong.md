# 51: Khung ứng dụng và điều hướng

Status: done

Blocked by: 01, 02

Giai đoạn: UI First · [Quy ước UI-only](../README.md#ui-only)

User story: 1, 58, 59, 63, 70, 87, 90

## Mục tiêu

Sau khi đăng nhập và đồng ý xử lý dữ liệu, người dùng vào một khung ứng dụng chung, nhận biết khu vực đang mở và chuyển màn hình theo vai trò.

## Phạm vi

Áp dụng [FUNCTIONAL_DESIGN §2 và §5](../../../docs/FUNCTIONAL_DESIGN.md) tại `client/src/app`. Giữ luồng phiên của [01](01-dang-nhap-web.md) trong [main.tsx](../../../client/src/app/main.tsx). Tận dụng thanh bên, header, ngăn kéo và hộp thoại hồ sơ của [Chat.tsx](../../../client/src/chat/Chat.tsx) từ [02](02-hoi-dap-dau-tien.md). Các khu vực chờ khi triển khai 51 đã có giao diện mẫu 52–54 trong bản xem trước. Bản production giữ các luồng thật 01–02 và loại fixture.

## Thành phần giao diện

- App Shell React + TypeScript gồm sidebar, header, điều hướng, vùng nội dung và lối vào tài khoản. Dùng lại các nút, tiêu đề và trạng thái tải, trống, lỗi giữa các màn hình.
- Chuẩn hóa màu, chữ, khoảng cách, bo góc và focus trong [tokens.css](../../../client/src/app/tokens.css). Giữ logo CTU, Be Vietnam Pro, xanh dương, trắng, cyan và vàng.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 51 khung, route, token thiết kế |
| Backend/Domain Owner | 01 và 02 có sẵn |
| Integration Owner | 51 ghép khung, 29 quyền, 47 kiểm chéo |
| Acceptance Owner | 51 · Web + hồi quy S1, 3 vai, 2 chế độ |
| Dữ liệu và điều kiện kiểm | UI · 01–02 và fixture khung riêng. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [01](01-dang-nhap-web.md), [02](02-hoi-dap-dau-tien.md).
- Ticket phụ thuộc trực tiếp gồm [52](52-ui-user.md), [53](53-ui-legal-officer.md), [54](54-ui-admin.md), [55](55-ui-mobile.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [01](01-dang-nhap-web.md), [02](02-hoi-dap-dau-tien.md), [29](29-cap-va-quan-ly-tai-khoan.md), [30](30-hoi-dap-tren-apk.md), [39](39-dong-bo-web-android.md), [47](47-kiem-tra-quyen-va-an-toan.md).

Xem [kiểm lại UUID cũ và tên nút hồ sơ](#follow-up-51) trong bản tổng nghiệm thu. 52 giữ dữ liệu riêng từng trang, 04 đối soát lượt hỏi và 29 quản lý khóa phiên.

### Phạm vi UI đã duyệt

| Nhóm | Màn hình và tương tác | Tích hợp sau UI |
|---|---|---|
| Khung và thành phần dùng chung | Một header, một điều hướng chính và một vùng nội dung. Dùng lại giao diện đăng nhập, đồng ý và hồ sơ của 01. Không có tự đăng ký. Chờ xác minh, lỗi hồ sơ, từ chối truy cập, tải, trống, lỗi và thử lại có cách thoát phù hợp. | 01 giữ xác thực. 02 giữ luồng chat đã có. 52–54 cung cấp nội dung từng trang. |
| Menu, tuyến và chế độ ADMIN | Trên Web, USER thấy khu cá nhân, LEGAL_OFFICER có thêm pháp chế, ADMIN có thêm cả pháp chế và quản trị. ADMIN chuyển sang USER rồi trở lại, đúng tiêu đề, mục đang chọn và lối quay lại. Không đổi tài khoản, giả danh hay gửi yêu cầu đổi quyền. Tuyến ngoài vai trò không hiện nội dung bị chặn. | 29 kiểm quyền trên server. 47 kiểm truy cập trực tiếp. 55 phân biệt Mobile với Web hẹp. |
| Điều hướng và khả năng tiếp cận | Thu gọn sidebar, mở và đóng drawer, Tab, Escape, trả focus, tên hỗ trợ của nút hồ sơ khớp nội dung hiển thị. Đổi tài khoản rồi Back, Forward, F5 không dùng lại liên kết riêng của chủ cũ. | 51 xử lý hai ghi chú tồn tại ở [§6.2](../reviews/ticket-ownership-audit.md#62-phạm-vi-gốc-và-bằng-chứng-ui-hiện-có). 52 giữ dữ liệu từng trang, 29 giữ phiên. |

### Hai mức nghiệm thu

**UI Acceptance.** Kiểm từng nhóm trên trình duyệt với fixture cô lập có nhãn, tách hồi quy 01–02. Ghi vai trò, kênh, kích thước, responsive, trạng thái, tương tác, điều hướng, bàn phím, focus và nhãn hỗ trợ. Kiểm mạng và bản build mặc định. Không ghi thật từ mẫu, không báo thành công giả, không xây Backend, API, DB, Builder hoặc chạy model thật cho fixture.

**Functional Acceptance.** Ticket chức năng nối API và cơ sở dữ liệu thật, kiểm quyền, nghiệp vụ, AI/KG khi áp dụng, lỗi, đọc lại và liên thông qua các seam gốc. Ghi bằng chứng riêng theo [quy ước](../README.md#acceptance). UI đạt không đóng phần chức năng.

## Tiêu chí nghiệm thu

- [x] Chưa đăng nhập, chưa đồng ý hoặc chưa xác minh được hồ sơ thì giữ màn hình tương ứng của 01. Sau khi vào ứng dụng, mở được chat và hồ sơ. Mỗi màn hình chỉ có một thanh điều hướng chính và một header.
- [x] Trên Web, USER thấy hỏi đáp, lịch sử, tra cứu và tài khoản. LEGAL_OFFICER có thêm pháp chế. ADMIN có cả pháp chế và quản trị. Chọn mục đổi đúng tiêu đề, nội dung và dấu đang chọn. Điều hướng trực tiếp tới mục ngoài vai trò không hiện nội dung đó.
- [x] ADMIN chuyển sang chế độ USER từ khu vực quản trị, chỉ còn giao diện người dùng và lối chuyển lại. Chuyển về thấy đủ hai khu vực. Cả hai lần giữ nguyên tài khoản, vai trò và quyền API theo C-03 (CONFIRMED). Không có thao tác giả danh.
- [x] Thu gọn thanh bên trên máy tính, mở và đóng ngăn kéo trên tablet và điện thoại. Dùng Tab và Escape được, đóng xong trả focus về nút mở. Không tràn ngang, che nội dung hoặc mất nút điều hướng.
- [x] Chat và tài khoản dùng chung nhận diện và token. Gửi câu hỏi, tải lại đúng hội thoại, đăng xuất rồi đăng nhập tài khoản khác không để lại nội dung, menu hay chế độ của tài khoản cũ.

## Seam kiểm thử

Kiểm trên trình duyệt với ba vai trò và hai phiên khác tài khoản ở 1440 × 900, 820 × 1180 và 390 × 844. Dùng tài khoản thử hoặc fixture giao diện cô lập cho menu. Hồi quy Seam 1 hiện có qua [identity.spec.ts](../../../client/tests/identity.spec.ts) và [chat.spec.ts](../../../client/tests/chat.spec.ts). Kiểm tra chuyển chế độ không gửi yêu cầu đổi vai trò.

## Ngoài phạm vi

Không đổi xác thực, RBAC phía server, REST/SSE hay logic chat. Không triển khai nội dung 52–55. Kiểm quyền thực tế và quản lý vai trò vẫn thuộc [29](29-cap-va-quan-ly-tai-khoan.md) và [47](47-kiem-tra-quyen-va-an-toan.md).

## Comments

### 12/12/2026 · Nghiệm thu Ticket 51 trên nhánh `codex/ui-51-app-shell`

**Kết quả.** Đạt **5/5** tiêu chí nghiệm thu. Chỉ sửa giao diện trong `client/`, giữ nguyên hoàn toàn Backend, RBAC phía server, API, cơ chế đăng nhập/phiên của 01 và luồng chat REST/SSE của 02. Không thêm dependency mới.

1. **Khung ứng dụng và luồng phiên 01.** [main.tsx](../../../client/src/app/main.tsx) giữ nguyên màn hình kiểm tra phiên, đăng nhập, đồng ý xử lý dữ liệu và thử tải lại hồ sơ của 01; sau khi đồng ý mới gắn [AppShell.tsx](../../../client/src/app/AppShell.tsx) với `key={user.id}`. Tái sử dụng [Account.tsx](../../../client/src/account/Account.tsx) (cả trên tuyến `#/account` lẫn hộp thoại hồ sơ ở header/ngăn kéo) và [Chat.tsx](../../../client/src/chat/Chat.tsx) (nhánh `useChat`, `ChatRecents`, `ChatMain`). Mỗi màn hình có đúng 1 `<header>`, 1 `<main>` và 1 `<nav aria-label="Điều hướng chính">` hiển thị.
2. **Điều hướng theo vai trò và chặn truy cập trực tiếp.** [navigation.ts](../../../client/src/app/navigation.ts) lọc menu theo 3 vai trò thật từ PostgreSQL (`USER`: Hỏi đáp, Lịch sử, Tra cứu văn bản, Tài khoản; `LEGAL_OFFICER`: thêm Pháp chế; `ADMIN`: thêm Pháp chế và Quản trị). Khu vực chờ 52–54 chỉ hiện tên và trạng thái chưa có giao diện qua [StateView.tsx](../../../client/src/app/StateView.tsx). Điều hướng trực tiếp tới `#/legal` hoặc `#/admin` ngoài vai trò hiển thị trạng thái từ chối (`role="alert"`), không lộ nội dung khu vực bị chặn.
3. **Chế độ USER của ADMIN (C-03).** Từ `Quản trị`, ADMIN chọn **Chuyển sang chế độ USER**: chuyển về `Hỏi đáp`, ẩn `Pháp chế` và `Quản trị`, hiện thanh trạng thái có nút **Quay lại chế độ Quản trị**, chặn truy cập trực tiếp `#/legal` và `#/admin` trong lúc bật chế độ, giữ nguyên email và vai trò `Quản trị viên` trên header. Kiểm tra mạng trong Playwright xác nhận **0 yêu cầu API** khi chuyển qua và chuyển lại; `localStorage` và `sessionStorage` đều rỗng.
4. **Responsive, thu gọn, ngăn kéo, bàn phím và giảm chuyển động.** Kiểm trên Chromium ở 6 kích thước **1440×900, 1024×768, 820×1180, 768×1024, 390×844 và 320×640**: thu gọn sidebar thành thanh biểu tượng `72px` trên máy tính (vẫn giữ nút điều hướng), mở/đóng ngăn kéo `<dialog>` trên tablet/điện thoại với `inert` cho nền, điều hướng `Tab`, đóng bằng `Escape` trả focus về đúng nút mở (cả ngăn kéo lẫn hộp thoại tài khoản), `scrollWidth === width` ở mọi kích thước, và `transition-duration: 0s` khi bật `prefers-reduced-motion: reduce`.
5. **Nhận diện, trạng thái dùng chung và cách ly phiên.** Chuẩn hóa [tokens.css](../../../client/src/app/tokens.css) (logo CTU, Be Vietnam Pro, xanh dương `#1f5ca9`, trắng, cyan `#00afef`, vàng `#f4b636`) và [shell.css](../../../client/src/app/shell.css). Dùng chung `StateView` cho trạng thái đang tải, trống và lỗi (đã thử chặn tải `/api/v1/conversations` rồi khôi phục bằng **Tải lại hội thoại**). Đăng xuất xóa sạch `history.state` và hash URL; đăng nhập tài khoản khác không kế thừa hội thoại, tuyến, menu hay chế độ USER của tài khoản cũ.

**Kiểm thử.**
- Unit test quy tắc điều hướng & phân quyền ([navigation.unit.ts](../../../client/tests/navigation.unit.ts)): **5/5 đạt** (`node --test`).
- Build & kiểm tra kiểu (`npm --prefix client run build`): `tsc --noEmit` và `vite build` **đạt** (còn 2 cảnh báo `MODULE_LEVEL_DIRECTIVE` sẵn có từ `lucide-react`). `npm --prefix client audit`: **0 lỗ hổng**. `git diff --check`: **đạt**.
- Playwright trên Chromium thật qua `deploy/test-web.ps1` (Docker Compose + PostgreSQL 17 + FastAPI + Caddy TLS, dọn sạch stack sau khi chạy): **26/26 đạt** (1,0 phút) — gồm hồi quy nguyên bản **13/13** [identity.spec.ts](../../../client/tests/identity.spec.ts), **9/9** [chat.spec.ts](../../../client/tests/chat.spec.ts) và **4/4** [shell.spec.ts](../../../client/tests/shell.spec.ts).

**Ảnh minh chứng Chromium (`.scratch/ctu-ai-assistant-mvp/evidence/51/`, 16 ảnh).**
- Vai trò & khu vực (1440×900): [USER Hỏi đáp](../evidence/51/user-desktop-1440.png) · [USER Tra cứu](../evidence/51/user-documents-1440.png) · [USER Tài khoản](../evidence/51/user-account-1440.png) · [USER bị chặn quyền](../evidence/51/user-denied-1440.png) · [LEGAL_OFFICER Pháp chế](../evidence/51/legal-desktop-1440.png) · [ADMIN Hỏi đáp](../evidence/51/admin-desktop-1440.png) · [ADMIN Quản trị](../evidence/51/admin-panel-1440.png).
- Chế độ USER của ADMIN: [Desktop 1440](../evidence/51/admin-user-mode-1440.png) · [Mobile 390](../evidence/51/admin-user-mode-mobile-390.png).
- Responsive, thu gọn & trạng thái lỗi: [Sidebar thu gọn 1440](../evidence/51/shell-collapsed-1440.png) · [Desktop 1024](../evidence/51/shell-desktop-1024.png) · [Tablet 768](../evidence/51/shell-tablet-768.png) · [Mobile 390](../evidence/51/shell-mobile-390.png) · [Ngăn kéo 390](../evidence/51/shell-drawer-390.png) · [Mobile 320](../evidence/51/shell-mobile-320.png) · [Lỗi tải chat 1440](../evidence/51/shell-chat-error-1440.png).

**Giới hạn.** Chưa triển khai nội dung nghiệp vụ của Ticket 52–55; chưa tích hợp LLM local, Neo4j hoặc dataset. Chưa commit, push hay merge.

### 12/12/2026 · Khắc phục 4 lỗi chặn sau code-review và nghiệm thu lại

Chuyển ticket về `in-progress`, viết test tái hiện đỏ trước khi sửa cho toàn bộ B1–B4 trong [shell.spec.ts](../../../client/tests/shell.spec.ts) (lượt đỏ trên Chromium + Compose xác nhận đúng 3 ca B1–B3 thất bại), sau đó triển khai tối thiểu và kiểm tra lại đủ 5/5 tiêu chí.

- **B1 — Skip link.** [AppShell.tsx](../../../client/src/app/AppShell.tsx) chặn hành vi mặc định trên `.skip-link` (`event.preventDefault()`) và chuyển focus trực tiếp vào `<main id="main-content" ref={mainRef}>`. Nhấn `Tab` → `Enter` trên `#/chat` và `#/documents` đều đưa focus vào `#main-content`, giữ nguyên `window.location.hash` (không chuyển sang `#main-content` hay gây 404), và điều hướng hash tiếp theo vẫn hoạt động bình thường.
- **B2 — Dialog focus & race condition.** [AppShell.tsx](../../../client/src/app/AppShell.tsx) gộp hai cờ modal và ba ref rời rạc thành một `activeModal: "drawer" | "account" | null` và một `returnFocusRef`, thống nhất toàn bộ đường đóng (`Escape` qua `onCancel`, nút `X`, click backdrop ngoài khung dialog, liên kết nav, resize sang desktop), đồng thời chặn race condition từ sự kiện `close` bất đồng bộ khi mở lại ngay `<dialog>` bằng `expectedClosesRef` + kiểm tra `dialog.open`. Focus chỉ khôi phục trong `useLayoutEffect` sau khi React gỡ `inert` và đóng `<dialog>`, xóa sạch `returnFocusRef` ngay sau khi dùng. [Chat.tsx](../../../client/src/chat/Chat.tsx) truyền `inputRef.current` qua `onSelectDone` khi chọn **Hội thoại mới** trong ngăn kéo để focus vào ô nhập câu hỏi sau khi nền hết `inert`. Đã kiểm đủ trên Chromium: ngăn kéo (`Escape`, `X`, backdrop, nav), header tài khoản (`Escape`, `X`, backdrop ngay sau đóng ngăn kéo bằng `X`), luồng ngăn kéo → mở hồ sơ → đóng (`X`, `Escape`, backdrop → trả focus về nút mở ngăn kéo), tablet `820×1180`, và **Hội thoại mới** trong ngăn kéo.
- **B3 — CSS responsive & tương phản.** [shell.css](../../../client/src/app/shell.css) nâng specificity các rule `@media` cho `.shell .shell-mode-bar` (`900px`: `padding-inline: 12px`; `600px`: `font-size: 12px`) và `.shell .state-view` (`600px`: `padding: 20px 8px`), đồng thời đổi viền `.btn-secondary` từ `--divider` sang `--line` (`#8094ac`, tương phản `≥ 3:1` trên nền trắng ở cả trạng thái thường và hover, giữ nguyên bảng màu CTU). Đã đo `computedStyle` và tỷ lệ tương phản trực tiếp trên Chromium.
- **B4 — Ảnh kiểm thử và ảnh nghiệm thu.** [shell.spec.ts](../../../client/tests/shell.spec.ts) lưu toàn bộ ảnh chạy tự động vào `client/test-results/` (đã nằm trong `.gitignore`). Đã chuyển và đối chiếu đủ 16 ảnh nghiệm thu mới vào [`.scratch/ctu-ai-assistant-mvp/evidence/51/`](../evidence/51/), cập nhật liên kết ở trên và xóa sạch `evidence/ui-01/` ở gốc repo.
- **Kiểm thử sau sửa.**
  - `node --test client/tests/navigation.unit.ts`: **5/5 đạt**.
  - `npm --prefix client run build` (`tsc --noEmit` + `vite build`): **đạt** (còn 2 cảnh báo `MODULE_LEVEL_DIRECTIVE` sẵn có của `lucide-react`).
  - `npm --prefix client audit --omit=dev`: **0 lỗ hổng**. `git diff --check`: **đạt**.
  - `deploy/test-web.ps1` chạy **2 lượt liên tiếp** trên Chromium + Docker Compose + PostgreSQL 17 + FastAPI + Caddy TLS (tự dọn container/volume/image): **26/26 đạt** (59,6s) và **26/26 đạt** (58,2s) — gồm 13/13 Ticket 01, 9/9 Ticket 02 và 4/4 Ticket 51 bao gồm toàn bộ assertion B1–B3 trên 6 kích thước `320, 390, 768, 820, 1024, 1440px`. Working tree không bị làm bẩn sau nhiều lượt chạy; Backend, DB, migrations, xác thực và các tài liệu tracker (`README.md`, Ticket 52–55) được giữ nguyên. Chưa commit, push, merge hoặc deploy.

### 12/12/2026 · Follow-up riêng của Ticket 51 sau khi rà soát Ticket 52

Hai phát hiện có từ bản 51 tại `1e1c03c`. Ghi nhận để xử lý riêng. Giữ nguyên trạng thái nghiệm thu 51 và cơ chế xác thực, kiểm tra chủ sở hữu của Backend.

- **P2 · UUID hội thoại còn trong lịch sử trình duyệt khi đổi tài khoản.** USER A gửi câu hỏi → Lịch sử → Tài khoản → đăng xuất → USER B đăng nhập cùng tab → Back về Lịch sử → F5. `history.state.conversation` của mục cũ có thể còn UUID của A. Rủi ro lộ định danh trên cùng trình duyệt. Kiểm tra không thấy B đọc được tiêu đề hoặc tin nhắn của A. [AppShell.tsx](../../../client/src/app/AppShell.tsx) sao chép trạng thái khi điều hướng, [main.tsx](../../../client/src/app/main.tsx) chỉ xóa mục hiện tại. Khi xử lý, giới hạn thông tin theo phiên, tránh mang UUID qua tuyến khác và vô hiệu hóa tham chiếu cũ khi đổi tài khoản. Nghiệm thu bằng Back, Forward và F5 sau đổi chủ, kiểm cả trạng thái, giao diện và yêu cầu mạng. Giữ nguyên kiểm tra khác chủ ở Backend.
- **P3 · Tên nút hồ sơ desktop.** [AppShell.tsx](../../../client/src/app/AppShell.tsx), `.shell-account` hiện email và vai trò nhưng tên hỗ trợ chỉ là “Hồ sơ cá nhân”. Axe-core 4.14.1 báo `label-content-name-mismatch`. Khi xử lý, cho tên hỗ trợ chứa định danh đang hiển thị, giữ tên ngắn ở chế độ chỉ có avatar. Kiểm lại bằng bàn phím, cây accessibility và axe trên desktop lẫn màn hình hẹp.

<a id="follow-up-51"></a>

### 14/12/2026 · Kiểm lại P2 và P3 trong UI First

**UI Acceptance PASS trên bản đã review.** 5/5 tiêu chí và 3/3 nhóm. [Báo cáo, môi trường và kết quả liên ticket](../reviews/ui-first-final-acceptance.md). Không dùng ngoại lệ.

- **P2 · Red.** Trên mã chạy của `876135c`, USER A gửi câu hỏi, qua Lịch sử, Tài khoản, đăng xuất rồi USER B đăng nhập. Lặp cả cùng tab lẫn đổi từ tab khác, mỗi cách hai lần. [user.spec.ts](../../../client/tests/user.spec.ts) thất bại 4/4 khi kiểm UUID trong trạng thái đang mở, kể cả Back, F5 và Forward. Không quan sát thấy B đọc được nội dung của A.
- **Green.** [main.tsx](../../../client/src/app/main.tsx) xử lý khi khởi tạo và khi duyệt lịch sử, kể cả ngoài AppShell. [navigation.ts](../../../client/src/app/navigation.ts) bỏ UUID chưa xác minh khỏi mục hiện tại. [AppShell.tsx](../../../client/src/app/AppShell.tsx) không sao chép trạng thái Chat sang tuyến khác. [Chat.tsx](../../../client/src/chat/Chat.tsx) chỉ đọc hội thoại đã biết trong phiên hoặc khớp danh sách của chủ hiện tại. Kiểm lại không còn UUID cũ trong mục đang mở, URL, Web Storage hay đường dẫn request của B, không có tiêu đề hoặc tin của A. Nếu không xác định được đích, UI cho đọc lại hoặc chọn lại. Khi chủ mới đã có danh sách rỗng và chưa chọn hội thoại, UI có thể giữ ô soạn mới, tách hẳn khỏi đích cũ. History API chỉ sửa được mục đang hoạt động. Không tuyên bố đã xóa mọi mục cũ.
- **Refactor và hồi quy.** Gom cách lấy tham chiếu trang Chat, giữ liên kết tạo muộn trong bộ nhớ. Đã tái hiện và sửa bốn trường hợp phát hiện khi review. Năm ca gồm về qua menu trước và sau 201, Back/Forward nhanh khi GET chậm, F5 lần hai sau lỗi danh sách và chọn Hỏi đáp từ đường dẫn gốc đều đạt. Nếu phải xác minh lại sau lỗi, chỉ so dấu băm theo mục với ID từ danh sách hiện tại. Không dùng dấu băm để gọi API hay xác thực. Không bổ sung kho dữ liệu, cơ chế đối soát 04 hoặc khóa phiên 29.
- **P3 · Red → Green.** Trước sửa, axe-core 4.14.1 báo `label-content-name-mismatch` 10 lần trong 16 lượt kiểm hai nút. Sau sửa, avatar dùng chung mang tên “Hồ sơ cá nhân”. Email và vai trò tham gia tên nút khi hiện. Kiểm cây accessibility, Tab, Enter, Escape và trả focus qua [shell](../../../client/tests/shell.spec.ts) và [mobile](../../../client/tests/mobile.spec.ts). 0 vi phạm trong 16 lượt kiểm lại và 48 lượt mở rộng. Giữ giao diện cũ.
- **Review trước khi xuất bản.** Tái hiện thêm UUID của A trong `PopStateEvent.state` khi B Back dù `history.state` đã sạch. Mục Chat mới chỉ lưu tham chiếu ngẫu nhiên và dấu băm theo mục để so với danh sách đã xác minh. Với mục cũ, dọn UUID khi truy cập cả ở mục hiện tại và trong sự kiện trước các listener phía sau. Không gửi UUID chưa xác minh hoặc đưa nháp sang phiên khác. Đăng nhập lại cùng chủ, Back và F5 đọc lại đúng bản lưu.
- **Hai hồi quy điều hướng.** Khi đã xác minh danh sách rồi, Back dùng bản trong bộ nhớ ngay cả khi lần tải danh sách tiếp theo lỗi. Sau F5 ở mục khác chủ, Forward qua Lịch sử không bị cảnh báo cũ chặn hội thoại hợp lệ. Ca kiểm riêng ghi nhận một GET tin của B, không có GET theo ID của A.
- **Kiểm chung.** Kết quả Playwright Compose và production được ghi trong [báo cáo cuối](../reviews/ui-first-final-acceptance.md). Hai follow-up 51 đã xử lý trong phạm vi UI của bản này. [Follow-up 01](01-dang-nhap-web.md#refresh-f5) đã được tác giả chấp nhận là giới hạn trải nghiệm, còn mở để đánh giá ở 29. Functional Acceptance của phần chưa tích hợp DEFERRED. Android APK chưa kiểm.
