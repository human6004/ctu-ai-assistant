# 44: Dọn đúng hạn và loại phản hồi khi chủ sở hữu xóa hội thoại

Status: ready-for-agent

Blocked by: 25, 28

Giai đoạn: P6

User story: 46, 47, 55, 58, 60, 79, 102, 103

**Mục tiêu.** Dữ liệu hết hạn tự biến mất. Xóa hội thoại có phản hồi lập tức loại cả nội dung lượt đã gửi khỏi hàng đợi.

**Phạm vi.** G-02, E-07, NFR-PR-01. Dùng lại các lệnh xóa trong backend cho người dùng, tác vụ định kỳ và khôi phục. Phần bản lưu snapshot thuộc 45. Không thêm tiến trình hay màn hình.

**Chủ trì và giao diện.** `operations` kích hoạt dọn theo cấu hình. `conversations` xóa dữ liệu phụ thuộc và gọi `delete_thread`, `memory` dọn theo chủ sở hữu qua interface AI. Tách vòng đời SSE, vết run và audit.

**Seam kiểm thử.** Seam 1. Dùng hai chủ sở hữu, mốc giờ kiểm soát được và dữ liệu ngay trước/sau hạn. Chạy tác vụ, thử đọc, xuất, xem hàng đợi và resume qua API với từng vai trò.

## Tiêu chí nghiệm thu

- [ ] Mặc định 180 ngày từ lần hoạt động cuối của hội thoại cho lịch sử, tóm tắt và checkpoint. Long-term Memory 365 ngày từ cập nhật cuối, vết run 90 ngày, audit 365 ngày. Đổi cấu hình làm đổi đúng tập phải dọn. Lưu lạnh audit vẫn TBD.
- [ ] Xóa theo yêu cầu có hiệu lực ngay. Cả xóa chủ động lẫn hết hạn đều loại tin nhắn, trích dẫn, checkpoint, nội dung lượt trong hàng đợi và sự kiện tạm. Không để tiếp tục run cũ. Không xóa nhầm memory còn hạn.
- [ ] Lượt có phản hồi bị xóa không còn đọc được qua API rà soát của LEGAL_OFFICER hoặc ADMIN. Dữ liệu khác, mục vừa cập nhật và tài khoản còn lại vẫn nguyên vẹn.
- [ ] Lặp lại sau lỗi một phần không phục hồi nội dung hay nhân đôi xử lý. Đối soát tham chiếu release sau dọn để xác định đúng bản lưu có thể thu hồi.

## Comments
