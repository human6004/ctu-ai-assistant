# ADR-0007 · Phiên Android qua Capacitor

Tác giả duyệt phương án A ngày 23/12/2026 cho Ticket 30. Quyết định chỉ áp dụng cho phiên Android.

## Bối cảnh

Web dùng cookie HttpOnly cùng origin và kiểm CSRF. WebView chạy mã React đóng gói, có origin riêng. API cấp khóa khôi phục ở [ADR-0006](0006-khoi-phuc-phien-web.md) sau khi kiểm cả hai thông tin xác thực cùng phiên.

## Quyết định

Plugin Capacitor nội bộ thực hiện đăng nhập, xoay phiên, lấy khóa và đăng xuất trên các tuyến hiện có. Refresh token chỉ ở native, mã hóa bằng khóa không xuất được trong Android Keystore và gắn với máy chủ. Không chuyển refresh token cho JavaScript. Access token và khóa khôi phục chỉ ở RAM. Đổi đích phải bỏ phiên cũ trước khi dùng đích mới.

Backend tách yêu cầu native khỏi cookie Web. Chỉ cho origin ứng dụng gọi phần REST và SSE cần cho chức năng cá nhân. Origin và nhãn client không chứng minh danh tính. Backend vẫn kiểm Bearer, đồng ý, chủ sở hữu, trạng thái phiên và quyền. Web giữ kiểm tra CSRF hiện có.

## Đánh đổi

Plugin lưu trữ chung ít mã hơn nhưng phải đưa refresh token qua JavaScript khi sử dụng. Phương án A cần duy trì mã Android và kiểm luồng xoay khi mất phản hồi. Keystore bảo vệ khóa lưu trữ. Mã độc trong WebView vẫn có thể thao tác qua phiên đang mở, nên chỉ nạp tài nguyên ứng dụng và giới hạn cầu nối.
