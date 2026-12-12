# 01: Đăng nhập Web bằng tài khoản cấp sẵn và quản lý phiên

Status: done

Blocked by: None

Giai đoạn: P1

User story: 1, 58, 59, 63, 64, 88, 117

**Mục tiêu.** Khởi động hệ thống trên laptop và dùng tài khoản ADMIN đầu tiên để đăng nhập, xem hồ sơ, đổi mật khẩu rồi đăng xuất.

**Phạm vi.** FR-US-01, C-03, G-01. Compose trên Windows/WSL 2 gồm proxy TLS, Web React + TypeScript/Vite, Python/FastAPI và PostgreSQL. Thêm dịch vụ khác khi có luồng sử dụng. Tài khoản ba vai trò trong test được cấp sẵn. Quản lý người dùng trên Web ở 29.

**Chủ trì và giao diện.** `identity` phục vụ xác thực và `/me` qua Public API. `app`, `account` và `transport` dùng client sinh từ OpenAPI. Theo SECURITY §2, Argon2id, access token ngắn hạn trong bộ nhớ, refresh token băm, xoay vòng và cookie `HttpOnly`, `Secure`, `SameSite` chống CSRF là PROPOSED.

**Seam kiểm thử.** Seam 1. Gọi HTTP với PostgreSQL thật qua testcontainers, hai tài khoản và cookie độc lập. Thử trên Web qua proxy.

## Tiêu chí nghiệm thu

- [x] Cài lần đầu có ADMIN, chạy lại không cấp trùng hay đặt lại mật khẩu. Không có tự đăng ký. Chỉ proxy tiếp nhận client. Bí mật ngoài Git, image và log.
- [x] Đăng nhập lần đầu thấy mục đích, loại dữ liệu, thời hạn, quyền xem/xuất/xóa. Chỉ ghi `terms_accepted_at` khi chấp nhận, tải lại giữ kết quả. Câu chữ TBD.
- [x] Đổi mật khẩu thành công, mật khẩu cũ hết tác dụng. Làm mới phiên hợp lệ, từ chối token cũ đã xoay hoặc bị thu hồi sau đăng xuất. Yêu cầu giả chủ sở hữu, thiếu xác thực hoặc CSRF không đổi hồ sơ.
- [x] Thử sai lặp lại bị giới hạn và khóa tạm theo cấu hình PROPOSED. Ghi audit thành công/thất bại cho đăng nhập và đổi mật khẩu, gồm người, thời điểm, hành động, đối tượng, kết quả, `request_id`.
- [x] Áp dụng quy ước PROPOSED ở API_DESIGN §2 cho các lát sau, gồm `/api/v1`, JSON UTF-8, thời gian có múi giờ, lỗi RFC 9457 và `request_id`. Quá hạn mức IP/tài khoản trả `429` kèm `Retry-After`.

## Comments

### 12/12/2026 · Bắt đầu triển khai

- Seam 1 đã chốt trong spec. Dùng `tests/api/test_identity.py` gọi HTTP trên PostgreSQL testcontainers với ba vai trò, cookie riêng. Kiểm đăng nhập → hồ sơ → đồng ý → đổi mật khẩu → xoay và thu hồi phiên. Thử thiếu xác thực, giả chủ sở hữu, CSRF, token cũ, sai lặp lại, vượt hạn mức và lỗi định dạng.
- Đối soát audit theo `request_id` trong môi trường thử riêng. Không mở API xem audit của ticket 38.
- Sinh client từ OpenAPI, thử bằng Chromium qua proxy TLS trên máy tính, tablet và điện thoại. Khởi động lại để kiểm ADMIN, mật khẩu và thời điểm chấp nhận. Giữ nguyên nhãn PROPOSED và TBD.

### 12/12/2026 · Nghiệm thu ticket 01

**Kết quả.** Đạt 5/5 tiêu chí. Kiểm trên Windows với Docker Desktop Linux, PostgreSQL 17.11 và Chromium chạy nền. Chỉ dùng tài khoản giả lập trong môi trường thử riêng. [Hướng dẫn chạy và kiểm thử](../../../README.md#chạy-web-trên-windows).

- **Khởi tạo và bí mật.** Caddy phục vụ bản build Vite, chỉ công bố `127.0.0.1:9443` trong lần thử. Mặc định dùng 8443. Kiểm HTTPS với CA của stack thử bằng Python, nhận HTTP 200. Chạy lại Compose sau đổi mật khẩu vẫn đúng một ADMIN, giữ nguyên ID, bản băm và mốc đồng ý. API dùng role PostgreSQL riêng, thiếu đường tự đăng ký. Đã kiểm quy tắc loại bí mật khỏi Git và Docker build context. Không tìm thấy ba giá trị secret thử trong log Compose, lịch sử hai image và metadata container API.
- **HTTP.** `uv run pytest -q` đạt 12/12 trong 10,42 giây. [Ca kiểm thử](../../../tests/api/test_identity.py) dùng PostgreSQL testcontainers thật, ADMIN, USER và LEGAL_OFFICER. Kiểm cách ly, từ chối giả chủ, thiếu xác thực, sai nguồn hoặc thiếu header CSRF, chỉ ghi nhận đồng ý rõ ràng, giữ mốc khi gửi lại. Kiểm thay mật khẩu, thu hồi mọi phiên, xoay refresh cookie, từ chối phát lại và ngăn tab cũ đăng xuất tài khoản khác.
- **Giới hạn và audit.** Thử ngưỡng 2 lần và khóa 2 giây, đăng nhập lại được sau khi hết hạn. Thử cấu hình mặc định qua proxy nhận lần lượt `401, 401, 401, 401, 429`, kèm `Retry-After: 300`. Kiểm hạn mức IP và tài khoản riêng. Đối soát bổ sung trên PostgreSQL thử khớp 4/4 sự kiện đăng nhập và đổi mật khẩu thành công/thất bại theo người, thời gian, hành động, đối tượng, kết quả và mã HTTP `X-Request-ID`. Không có email, mật khẩu hay token trong 4 sự kiện. Role API không có quyền UPDATE, DELETE, TRUNCATE audit. Mật khẩu băm Argon2id.
- **Hợp đồng.** OpenAPI sinh từ FastAPI. SDK TypeScript sinh bằng `@hey-api/openapi-ts`. Kiểm JSON UTF-8, thời gian có múi giờ, lỗi `application/problem+json` có `request_id` khớp header, kể cả lỗi proxy 413 và khi tạm dừng API thử để nhận 502.
- **Web.** `deploy/test-web.ps1` đạt 5/5 ca Playwright trong 6,9 giây sau khi khởi động. [Ca kiểm thử](../../../client/tests/identity.spec.ts) kiểm Tab, Enter, hiện/ẩn mật khẩu, chặn gửi lặp, lỗi kết nối, tải lại trước/sau đồng ý, đăng xuất, mật khẩu cũ/mới. Web Storage trống, JavaScript không đọc được refresh cookie. Kiểm kích thước 1440×900, 1024×768, 820×1180, 768×1024, 390×844 và 320×640. Đã xem lại ảnh, không tràn ngang. Đã dọn container, volume và bí mật thử.
- **Kiểm tra mã.** Ruff, mypy, TypeScript, sinh client, build Vite và Docker đạt. `npm audit` báo 0 lỗ hổng. Vite báo 2 cảnh báo `MODULE_LEVEL_DIRECTIVE` cho `use client` của lucide-react. Đã thử các biểu tượng và nút trong bản build thực tế. Đã rà riêng quy ước và spec, sửa lỗi phiên giữa các tab, trạng thái lỗi khôi phục, phản hồi proxy và cấu hình thử.

**Ảnh Chromium.** [Máy tính](../evidence/01/login-1440.png) · [Tablet](../evidence/01/login-820.png) · [Điện thoại](../evidence/01/login-390.png) · [Đang gửi](../evidence/01/loading.png) · [Sai mật khẩu](../evidence/01/login-error.png) · [Thông báo lần đầu](../evidence/01/notice.png) · [Hồ sơ](../evidence/01/profile.png) · [Đổi mật khẩu](../evidence/01/password.png).

**Nhận diện và giới hạn.** Đã đối chiếu từng byte [logo gốc CTU](https://www.ctu.edu.vn/images/branding/logo/CTU_logo.png) với tệp trong Web. [Tranh nền](../../../client/public/campus.webp) là minh họa tạo bằng ImageGen tích hợp theo [mô tả gốc](../evidence/01/campus-prompt.txt). [Design token](../../../client/src/app/tokens.css) dùng chung trong React. Kích thước tablet và điện thoại được mô phỏng bằng Chromium, chưa thử thiết bị Android thật. Câu chữ thông báo vẫn TBD. Thời hạn phiên, ngưỡng giới hạn và cơ chế bảo vệ ở SECURITY §2 vẫn PROPOSED. Chưa triển khai quản lý người dùng hay màn hình tra cứu audit.
