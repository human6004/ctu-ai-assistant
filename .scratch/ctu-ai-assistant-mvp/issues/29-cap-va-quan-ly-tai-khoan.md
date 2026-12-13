# 29: Cấp tài khoản và kiểm tra quyền sau khi đổi hồ sơ

Status: ready-for-agent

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

Giữ xác thực 01 và mọi yêu cầu bảo mật CONFIRMED. Thuật toán, lưu hoặc dẫn xuất khóa và API cụ thể **TBD**.

## Tiêu chí nghiệm thu

- [ ] ADMIN tạo USER, LEGAL_OFFICER với email, mật khẩu ban đầu, vai trò, đơn vị và chức danh. Tài khoản được cấp đăng nhập được. Từ chối tạo trùng hoặc thao tác quản trị từ hai vai trò còn lại.
- [ ] Đổi vai trò, khóa và mở khóa có hiệu lực khi kiểm quyền trên server. Không dùng phiên cũ để vượt khóa hoặc duy trì quyền đã mất. Audit không ghi mật khẩu.
- [ ] Chủ tài khoản sửa được đơn vị, chức danh, cách xưng hô. Tải lại vẫn đúng, không hỏi giới tính hay cho đổi vai trò qua hồ sơ. Đơn vị chưa có căn cứ chỉ phục vụ tài khoản.
- [ ] ADMIN bật rồi tắt chế độ USER, Web ẩn rồi hiện lại khu vực quản trị và pháp chế. Quyền thực trên API giữ nguyên, không có chức năng giả danh người khác.

## Comments
