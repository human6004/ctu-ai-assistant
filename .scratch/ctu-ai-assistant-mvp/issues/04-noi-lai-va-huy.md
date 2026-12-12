# 04: Gửi lại, nối lại và dừng một lượt mà không chạy hai lần

Status: ready-for-agent

Blocked by: 02

Giai đoạn: P1

User story: 14, 32, 33, 34, 50, 58

**Mục tiêu.** Người dùng mất mạng vẫn theo dõi tiếp được. Chỉ lệnh dừng chủ động mới hủy suy luận đang chạy.

**Phạm vi.** API_DESIGN §4.2 và CODEBASE_DESIGN §4. Giữ sự kiện tạm trong run và một khoảng ngắn sau khi xong (TBD, cấu hình được). Cơ chế bộ đệm trong tiến trình và đối soát khi khởi động là PROPOSED.

**Chủ trì và giao diện.** `conversations` sở hữu tác vụ và ID sự kiện, `transport` nối lại bằng `Last-Event-ID`, `chat` có nút dừng gọi REST → `cancel_run`. Giữ phần ghi lịch sử độc lập với kết nối HTTP.

**Seam kiểm thử.** Seam 1. Hai client HTTP đọc SSE thật, dùng adapter giả biết chờ, đếm lần gọi, nhận hủy và trả kết quả muộn. Kiểm cả trường hợp đổi tài khoản.

## Tiêu chí nghiệm thu

- [ ] NFR-PF-02. Giới hạn số lượt suy luận đồng thời. Hàng đợi hữu hạn và giới hạn chờ là PROPOSED, giá trị cấu hình TBD. Đầy hoặc chờ quá hạn trả `UNAVAILABLE` kèm thông báo bận, khác `429` do rate limit. Hủy khi đang chờ không chạy model.

- [ ] Gửi đồng thời cùng tài khoản, hội thoại, khóa và nội dung nhận cùng run, một tin nhắn và một lần xử lý. Cùng khóa khác nội dung báo xung đột. Không chia sẻ khóa xuyên tài khoản.
- [ ] Mất mạng không hủy run. Nối lại lúc có sự kiện mới chỉ nhận ID lớn hơn mốc, không hụt hay nhân đôi. Mở thêm tab không làm tăng số lần gọi model.
- [ ] Khi đã xong, tải lại đọc tin nhắn, trạng thái và trích dẫn nếu có từ lịch sử, kể cả sau khi bộ đệm hết hạn. Không lưu SSE dài hạn. Khởi động lại báo gián đoạn với run mất tác vụ, không tự chạy lại.
- [ ] Hủy lặp an toàn, truyền hủy đến suy luận, nhả tài nguyên và lưu trạng thái thực thi. Khi hủy đua với hoàn tất chỉ một kết quả cuối thắng, chặn kết quả muộn. Không thêm trạng thái quyết định pháp lý. Người khác không hủy hoặc nối lại được.

## Comments
