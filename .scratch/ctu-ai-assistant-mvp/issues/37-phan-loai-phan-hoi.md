# 37: Đi từ tổng quan pháp chế tới xử lý một phản hồi

Status: ready-for-agent

Blocked by: 28

Giai đoạn: P5

User story: 58, 67, 68, 69, 71, 79, 80, 86, 87, 103

**Mục tiêu.** LEGAL_OFFICER hoặc ADMIN mở hàng đợi từ tổng quan, phân loại lỗi và ghi cách xử lý mà không được đọc hội thoại riêng.

**Phạm vi.** J5, FR-LO-08, FR-AD-09/10. Số văn bản, release active, phản hồi đang chờ và cảnh báo cơ bản. Tóm tắt và thống kê theo lĩnh vực hoặc hiệu lực (story 86, FR-LO-06) giữ Could-have dù yêu cầu đã CONFIRMED.

**Chủ trì và giao diện.** `legal` dùng API tổng quan và hàng đợi của `conversations`, lưu phân loại, người xử lý, ghi chú và tình trạng. Lấy số liệu của bản đang phục vụ qua registry.

**Seam kiểm thử.** Seam 1. Tạo hai hội thoại nhiều lượt, gửi đúng một phản hồi, đọc trên Web với cả ba vai trò. Đổi trạng thái, tải lại và kiểm quyền đọc trực tiếp.

## Tiêu chí nghiệm thu

- [ ] Tổng quan phản ánh số văn bản, đúng release, cảnh báo và số phản hồi chờ. Sau khi xử lý, trạng thái và số chờ khớp. Khi chưa có release, không giả số liệu.
- [ ] Chỉ hiện câu hỏi gốc, câu hỏi viết lại, câu trả lời, căn cứ, `release_id` và ghi chú của lượt đã gửi. Không hiện lượt lân cận, memory, checkpoint hay liên kết mở toàn bộ lịch sử. USER không xem hoặc sửa hàng đợi.
- [ ] Phân biệt lỗi dữ liệu, truy xuất, diễn giải và ngoài phạm vi. Lưu được ghi chú xử lý và người xử lý. Lỗi dữ liệu chuyển sang quy trình chỉnh sửa cho release sau, lỗi hệ thống chuyển quản trị xem xét. Không tự đổi căn cứ hoặc đăng nội dung ra kênh khác.

## Comments
