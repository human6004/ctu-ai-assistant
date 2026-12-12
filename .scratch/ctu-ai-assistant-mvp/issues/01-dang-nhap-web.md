# 01: Đăng nhập Web bằng tài khoản cấp sẵn và quản lý phiên

Status: ready-for-agent

Blocked by: None

Giai đoạn: P1

User story: 1, 58, 59, 63, 64, 88, 117

**Mục tiêu.** Khởi động hệ thống trên laptop và dùng tài khoản ADMIN đầu tiên để đăng nhập, xem hồ sơ, đổi mật khẩu rồi đăng xuất.

**Phạm vi.** FR-US-01, C-03, G-01. Compose trên Windows/WSL 2 gồm proxy TLS, Web React + TypeScript/Vite, Python/FastAPI và PostgreSQL. Thêm dịch vụ khác khi có luồng sử dụng. Tài khoản ba vai trò trong test được cấp sẵn. Quản lý người dùng trên Web ở 29.

**Chủ trì và giao diện.** `identity` phục vụ xác thực và `/me` qua Public API. `app`, `account` và `transport` dùng client sinh từ OpenAPI. Theo SECURITY §2, Argon2id, access token ngắn hạn trong bộ nhớ, refresh token băm, xoay vòng và cookie `HttpOnly`, `Secure`, `SameSite` chống CSRF là PROPOSED.

**Seam kiểm thử.** Seam 1. Gọi HTTP với PostgreSQL thật qua testcontainers, hai tài khoản và cookie độc lập. Thử trên Web qua proxy.

## Tiêu chí nghiệm thu

- [ ] Cài lần đầu có ADMIN, chạy lại không cấp trùng hay đặt lại mật khẩu. Không có tự đăng ký. Chỉ proxy tiếp nhận client. Bí mật ngoài Git, image và log.
- [ ] Đăng nhập lần đầu thấy mục đích, loại dữ liệu, thời hạn, quyền xem/xuất/xóa. Chỉ ghi `terms_accepted_at` khi chấp nhận, tải lại giữ kết quả. Câu chữ TBD.
- [ ] Đổi mật khẩu thành công, mật khẩu cũ hết tác dụng. Làm mới phiên hợp lệ, từ chối token cũ đã xoay hoặc bị thu hồi sau đăng xuất. Yêu cầu giả chủ sở hữu, thiếu xác thực hoặc CSRF không đổi hồ sơ.
- [ ] Thử sai lặp lại bị giới hạn và khóa tạm theo cấu hình PROPOSED. Ghi audit thành công/thất bại cho đăng nhập và đổi mật khẩu, gồm người, thời điểm, hành động, đối tượng, kết quả, `request_id`.
- [ ] Áp dụng quy ước PROPOSED ở API_DESIGN §2 cho các lát sau, gồm `/api/v1`, JSON UTF-8, thời gian có múi giờ, lỗi RFC 9457 và `request_id`. Quá hạn mức IP/tài khoản trả `429` kèm `Retry-After`.

## Comments
