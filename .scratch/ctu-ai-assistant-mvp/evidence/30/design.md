# Ticket 30 · Thiết kế và kế hoạch kiểm

Ngày 23/12/2026, tác giả chọn phương án A. [ADR-0007](../../../../docs/adr/0007-phien-android.md) ghi phạm vi quyết định. D-05, D-07, J-02 và FR-US-07 đã chốt. Không thay đổi nội dung thông báo lần đầu (TBD), hạn mức thử hay chính sách phát hành.

## Phân công

02 là phụ thuộc cứng duy nhất. Giữ giao diện cá nhân 51/52/55 và luồng 01/29. 30 sở hữu cấu hình, phiên native và tích hợp REST/SSE qua Capacitor. Ba vai trò đều hỏi đáp. Story 87 giữ phạm vi nghiệp vụ trên Web theo SCOPE §1. 39 kiểm hai chiều và memory. 47 kiểm quyền và an toàn xuyên hệ thống.

## Thứ tự triển khai

1. AC2, story 1, 59, 63, 66. Kiểm đăng nhập, đồng ý, hồ sơ, xoay, khóa cùng phiên và thu hồi bằng HTTP với PostgreSQL thử. Chỉnh api.py và backend/identity.py. Web vẫn phải qua Origin và CSRF.
2. AC3, story 3, 35, 70, 87. Kiểm preflight, ba vai, SSE, Dừng và đối soát. Dùng Caddy, PostgreSQL, adapter sau ChatModelPort của 02/04. Không mở quản trị cho WebView.
3. AC1, story 65. App và transport nhận origin HTTPS từ cấu hình native. Kiểm từ chối URL sai, chuyển hướng, đổi máy chủ khi còn phiên. Dùng giao diện 55 trước đăng nhập và trong Tài khoản. Tách máy chủ khi dùng kho biên nhận 29.
4. Đóng gói Vite production riêng bằng Capacitor. Kiểm APK, plugin, Keystore, Back, foreground, bàn phím và HTTPS. Web kiểm trên Chromium riêng. Ghi bằng chứng từng môi trường, kiểm chất lượng và review độc lập.

Seam 1 theo spec là REST/SSE. Kiểm bổ trợ qua giao diện cấu hình, trình duyệt và APK. Mỗi thay đổi hành vi có ca đỏ trước khi sửa. Chỉ đánh dấu đạt khi đủ bằng chứng của chính môi trường đó.
