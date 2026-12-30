# 29: Cấp tài khoản và kiểm tra quyền sau khi đổi hồ sơ

Status: done

Blocked by: 01

Giai đoạn: P5

User story: 1, 29, 58, 62, 63, 70, 87, 89, 90

**Mục tiêu.** ADMIN cấp tài khoản để cán bộ đăng nhập ngay. Người dùng cập nhật thông tin của mình mà không tự cấp thêm quyền.

**Phạm vi.** FR-AD-01, FR-AD-02, FR-US-01, C-03. Dùng trang Người dùng và vai trò trên Web và Cài đặt tài khoản dùng chung hai kênh. Phân biệt vai trò phần mềm, chức danh và đối tượng áp dụng.

**Chủ trì và giao diện.** `identity` kiểm phiên và quyền tại API người dùng, vai trò, `/me` và tùy chọn. `admin`, `account` và `app` dùng client sinh sẵn. Backend tạo `user_context` từ phiên đã xác thực.

**Seam kiểm thử.** Seam 1. Gọi REST bằng cả ba vai trò, thử lại với phiên cũ sau thay đổi. Kiểm giao diện tương ứng trên Web.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 54 cấp, 52 sửa, 51 chế độ, 55 Mobile |
| Backend/Domain Owner | 29 identity, hồ sơ, quyền, phiên và khóa |
| Integration Owner | 29 nối hai form, cấp lại khóa và cấp ngữ cảnh phiên |
| Acceptance Owner | 29 · S1 + Web, lưu rồi tải lại, phiên cũ, khóa và thu hồi |
| Dữ liệu và điều kiện kiểm | **Thử** · ba vai trò, đăng nhập và refresh thật. [S1 của 18](../reviews/ticket-ownership-audit.md#nghiem-thu-18) do 18 kiểm. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [01](01-dang-nhap-web.md).
- Ticket phụ thuộc trực tiếp gồm [38](38-tra-cuu-audit.md), [39](39-dong-bo-web-android.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [51](51-khung-ung-dung-va-dieu-huong.md), [52](52-ui-user.md), [54](54-ui-admin.md), [55](55-ui-mobile.md).
- Phối hợp ngoài DAG với [04](04-noi-lai-va-huy.md), [18](18-doi-tuong-va-xung-dot.md).

### Vòng đời phiên và quyền nhận khóa

- Backend quản lý `login_session_id` cho từng lần đăng nhập, độc lập với refresh token. Xoay refresh token hợp lệ giữ nguyên `login_session_id` và phạm vi khóa. Đăng nhập mới có phiên và khóa riêng, kể cả cùng tài khoản. Backend cấp, cấp lại sau xác thực và thu hồi quyền nhận khóa. Cấp `user_context` đáng tin từ phiên cho phép kiểm S1 của 18.
- 52 chỉ giữ khóa giải mã trong RAM. Không lưu khóa dạng rõ trong IndexedDB, localStorage, sessionStorage hoặc `history.state`. Chỉ khôi phục dữ liệu IndexedDB mã hóa đúng phiên sau xác thực lại khi F5. Không truyền khóa qua BroadcastChannel. Không thay thế biện pháp phòng XSS.
- Kiểm đăng xuất, đổi người, đăng nhập lại, thu hồi và nhiều tab. Xóa khóa khỏi RAM, báo đổi phiên, dọn trạng thái theo chính sách và bỏ kết quả muộn. Lỗi kho, mất mạng hoặc chưa xác minh thì cho thử lại an toàn, không dùng bản rõ. Kiểm tích hợp với 04 và 52 sau UI First.

Giữ xác thực 01 và mọi yêu cầu bảo mật CONFIRMED. Tác giả duyệt D1 và E1 cho dẫn xuất khóa, API và điều kiện ghi trước POST. Xem [ADR-0006](../../../docs/adr/0006-khoi-phuc-phien-web.md).

## Tiêu chí nghiệm thu

- [x] ADMIN tạo USER, LEGAL_OFFICER với email, mật khẩu ban đầu, vai trò, đơn vị và chức danh. Tài khoản được cấp đăng nhập được. Từ chối tạo trùng hoặc thao tác quản trị từ hai vai trò còn lại.
- [x] Đổi vai trò, khóa và mở khóa có hiệu lực khi kiểm quyền trên server. Không dùng phiên cũ để vượt khóa hoặc duy trì quyền đã mất. Audit không ghi mật khẩu.
- [x] Chủ tài khoản sửa được đơn vị, chức danh, cách xưng hô. Tải lại vẫn đúng, không hỏi giới tính hay cho đổi vai trò qua hồ sơ. Đơn vị chưa có căn cứ chỉ phục vụ tài khoản.
- [x] ADMIN bật rồi tắt chế độ USER, Web ẩn rồi hiện lại khu vực quản trị và pháp chế. Quyền thực trên API giữ nguyên, không có chức năng giả danh người khác.

## Comments

### Kiểm tích hợp sau 29 · bàn giao từ 04

Đã kiểm bốn nhóm dưới đây trong [ma trận 29](../evidence/29/README.md). Giữ nguyên bốn tiêu chí gốc và DAG. Đối chiếu [04](04-noi-lai-va-huy.md#comments), [52](52-ui-user.md#comments) và [phân công](../reviews/ticket-ownership-audit.md#doi-soat-04).

- [x] Cùng `login_session_id` qua refresh và F5. Thử mất 201 và 202 trước và sau commit, GET lỗi, Back/Forward và nhiều tab. Xác thực lại rồi khôi phục khóa đối soát trong đúng phiên, đúng chủ và đúng đích. Đếm riêng POST tạo, POST gửi, refresh và số lần gọi model. Không tự gửi lại hoặc Dừng nhầm.
- [x] Đăng nhập mới cùng chủ, đổi tài khoản, đổi mật khẩu, đăng xuất và thu hồi từ tab khác trong khi chờ 201, 202, đối soát hoặc SSE. Chặn cấp lại khóa cũ, dọn khóa RAM, bỏ phản hồi đến muộn. Kiểm mất cookie khi xoay phiên cùng follow-up 01.
- [x] Kho bị chặn, lỗi, mất khóa hay chưa xác minh phải giữ cảnh báo và cho đọc lại an toàn. Kiểm không lộ khóa, ID và nội dung trong URL, log, lịch sử, kho trình duyệt dạng rõ hoặc BroadcastChannel.
- [x] Cùng 52 kiểm khôi phục từ khóa, số hiệu, lĩnh vực, hiệu lực, ngày xét và văn bản đang xem trong đúng phiên. Đổi phiên không phục hồi dữ liệu cũ.

### Bắt đầu Ticket 29

- Worktree riêng trên `codex/29-account-session`, từ `origin/master` tại `c86b26e` (05). 01 đã done. Giữ nguyên tiêu chí và checklist bàn giao 04.
- [Đề xuất thiết kế, các quyết định chờ tác giả và ma trận kiểm thử](../evidence/29/design.md). Chưa sửa mã nguồn hoặc migration.
- Baseline ban đầu đạt `uv lock --check --offline` và 19/19 Node. Chưa kiểm lại pytest, Playwright, build và audit. Chưa nghiệm thu chức năng.

### Triển khai và review · 22/12/2026

Tác giả đã duyệt A1–E1. Đã triển khai [thiết kế](../evidence/29/design.md) và [ADR-0006](../../../docs/adr/0006-khoi-phuc-phien-web.md). Chỉ bản rõ khóa chống trùng ở RAM. Cần transaction IndexedDB hoàn tất trước mỗi POST tạo hoặc gửi. Phân biệt đơn vị tài khoản với tổ chức pháp lý. Giữ từ chối an toàn của 01 nếu mất phản hồi xoay cookie.

- 003 có dữ liệu, lỗi DDL, 004, cài lặp, chạy đua với refresh, rollback audit, ba vai trò, chủ hội thoại và ngắt SSE đã qua pytest. Chạy lại sau refactor đạt 120/120.
- Hai hướng [review và kiểm lại](../evidence/29/reviews.md) đã kiểm các bản sửa. Giữ in-progress đến hết vòng Playwright và ma trận nghiệm thu.

### Nghiệm thu · 22/12/2026

**PASS 4/4 tiêu chí gốc và 4/4 mục bàn giao 04.** [Báo cáo và ma trận](../evidence/29/README.md) · [Review độc lập và bản sửa](../evidence/29/reviews.md) · [Danh sách tệp](../evidence/29/files.md).

- ADMIN cấp được USER và LEGAL_OFFICER. Cấm quản trị mọi ADMIN. Quyền trên API độc lập chế độ hiển thị. Khóa, đổi vai trò và đổi mật khẩu thu hồi mọi phiên đích. Mở khóa cần đăng nhập lại. Đăng xuất kết thúc phiên tương ứng. Đã kiểm cạnh tranh với refresh, SSE, nhiều tab và thiết bị.
- Hồ sơ lưu thật, kiểm xung đột và tải lại. Đơn vị tài khoản chưa xác minh không dùng làm org_id pháp lý. [ADMIN Web](../evidence/29/accounts-web.png) · [ADMIN hẹp](../evidence/29/accounts-narrow.png) · [Hồ sơ Web](../evidence/29/profile-web.png) · [Hồ sơ Mobile](../evidence/29/profile-mobile.png).
- F5 cùng phiên lấy lại khóa sau xác thực. Mất 201 hoặc 202 chỉ đối soát qua GET. Hỏng kho không tự gửi lại. Kiểm năm bộ lọc và chi tiết với nguồn thử của 52. Đăng nhập mới không mở lại bản mã cũ.
- Pytest 120/120, Node 20/20, preview 215/215 và production 20/20. Kiểm CI 05, OpenAPI, SDK, production image, audit và diff đạt. Baseline và các lượt trượt trước sửa được ghi trong báo cáo.
- Giới hạn của 01 khi mất phản hồi xoay cookie giữ nguyên. Không thu hồi tuyệt đối dữ liệu đã cấp cho tab offline. DEFERRED theo ownership cho suy luận pháp lý, dữ liệu văn bản thật, tổ chức chính thức, kiểm bảo mật liên thông và APK. Không đổi DAG. Nghiệm thu trên worktree, chưa commit hay merge.

### Kiểm lại độc lập trước PR · 22/12/2026

Hai hướng [Standards và Spec](../evidence/29/reviews.md#review-độc-lập-trước-khi-phát-hành-nhánh) đã kiểm lại các bản sửa. Chốt **PASS 4/4 tiêu chí gốc, 4/4 bàn giao 04 và A1–E1**. Không đổi nội dung tiêu chí, dependency hay ownership.

- [Ma trận cuối](../evidence/29/README.md) gồm Pytest 124/124, Node 20/20, Chromium preview 221/221, production 22/22, build và kiểm image, OpenAPI/SDK, lint, kiểm kiểu và audit. [Danh sách 67 tệp](../evidence/29/files.md).
- Bổ sung kiểm deadlock khi đổi người đồng thời PATCH, quota 403, rollback khi access hết hạn, refresh lỗi sau khi rời trang, lỗi ghi kép IndexedDB, biên nhận khác đích và dấu chờ khác phiên. Chặn lộ bí mật khi test thất bại, kiểm bằng chuỗi ngẫu nhiên trong tiến trình cô lập.
- Thu hồi ngăn cấp lại khóa, không thể xóa tuyệt đối dữ liệu đã cấp cho thiết bị offline. Mất phản hồi xoay cookie có thể cần đăng nhập lại. Nguồn mẫu 52, Mobile mô phỏng và các phần DEFERRED giữ phạm vi như trên. Không deploy.
