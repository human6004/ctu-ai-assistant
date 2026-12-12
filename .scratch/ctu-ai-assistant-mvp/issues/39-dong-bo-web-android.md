# 39: Tiếp tục cùng hội thoại và memory giữa Android và Web

Status: ready-for-agent

Blocked by: 25, 28, 29, 30, 32

Giai đoạn: P5

User story: 3, 10, 29, 32, 33, 41, 44, 46, 47, 48, 49, 50, 54, 55, 62, 67, 70, 87, 90

**Mục tiêu.** Bắt đầu hỏi trên điện thoại, mở Web theo dõi tiếp cùng lượt rồi quay lại điện thoại để xem kết quả, căn cứ và dữ liệu cá nhân đã đổi.

**Phạm vi.** J7, C-12, FR-US-07/08. Kiểm hai chiều dựa trên trạng thái server khi mở hoặc tải lại. Không đồng bộ đẩy, push notification hay bộ nhớ cục bộ riêng. Không buộc công cụ tự động hóa UI.

**Chủ trì và giao diện.** `app`, `transport`, `chat`, `account` và `documents` dùng cùng Public API, client sinh và ID run. `conversations` trả trạng thái, SSE và kết quả lưu cho chủ sở hữu.

**Seam kiểm thử.** Seam 1. Hai client đăng nhập độc lập với cùng tài khoản, một phiên tài khoản khác, fixture trên DB thật và adapter giả có đếm lần gọi. Bổ trợ bằng APK và Web.

## Tiêu chí nghiệm thu

- [ ] Hỏi trên APK rồi mở Web, thấy đúng danh sách, tiêu đề và trạng thái đang xử lý. Theo dõi cùng run, trả lời làm rõ hoặc dừng trên kênh kia, không tạo lượt trùng. Kết quả đã xong lấy từ lịch sử.
- [ ] Từ Web thay hồ sơ, cách xưng hô, đổi tên hội thoại và xóa mục memory. Mở lại Android phản ánh đúng thay đổi. Thử chiều ngược lại, tìm và xuất lịch sử của mình rồi xóa hội thoại trên APK. Tải lại Web không còn hội thoại đó.
- [ ] Trên hai kênh hỏi, xem trích dẫn, tra văn bản, gửi phản hồi có thông báo trước. Thử đủ ba vai trò, quyền cá nhân giống nhau. Không thấy tính năng pháp chế và quản trị trên Android. Thoát rồi chuyển tài khoản không lộ dữ liệu cũ.

## Comments
