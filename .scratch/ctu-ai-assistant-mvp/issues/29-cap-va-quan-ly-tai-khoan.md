# 29: Cấp tài khoản và kiểm tra quyền sau khi đổi hồ sơ

Status: ready-for-agent

Blocked by: 01

Giai đoạn: P5

User story: 1, 29, 58, 62, 63, 70, 87, 89, 90

**Mục tiêu.** ADMIN cấp tài khoản để cán bộ đăng nhập ngay. Người dùng cập nhật thông tin của mình mà không tự cấp thêm quyền.

**Phạm vi.** FR-AD-01, FR-AD-02, FR-US-01, C-03. Dùng trang Người dùng và vai trò trên Web và Cài đặt tài khoản dùng chung hai kênh. Phân biệt vai trò phần mềm, chức danh và đối tượng áp dụng.

**Chủ trì và giao diện.** `identity` kiểm phiên và quyền tại API người dùng, vai trò, `/me` và tùy chọn. `admin`, `account` và `app` dùng client sinh sẵn, cùng hồ sơ cấp cho `user_context`.

**Seam kiểm thử.** Seam 1. Gọi REST bằng cả ba vai trò, thử lại với phiên cũ sau thay đổi. Kiểm giao diện tương ứng trên Web.

## Tiêu chí nghiệm thu

- [ ] ADMIN tạo USER, LEGAL_OFFICER với email, mật khẩu ban đầu, vai trò, đơn vị và chức danh. Tài khoản được cấp đăng nhập được. Từ chối tạo trùng hoặc thao tác quản trị từ hai vai trò còn lại.
- [ ] Đổi vai trò, khóa và mở khóa có hiệu lực khi kiểm quyền trên server. Không dùng phiên cũ để vượt khóa hoặc duy trì quyền đã mất. Audit không ghi mật khẩu.
- [ ] Chủ tài khoản sửa được đơn vị, chức danh, cách xưng hô. Tải lại vẫn đúng, không hỏi giới tính hay cho đổi vai trò qua hồ sơ. Đơn vị chưa có căn cứ chỉ phục vụ tài khoản.
- [ ] ADMIN bật rồi tắt chế độ USER, Web ẩn rồi hiện lại khu vực quản trị và pháp chế. Quyền thực trên API giữ nguyên, không có chức năng giả danh người khác.

## Comments
