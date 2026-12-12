# 36: Tra cây đơn vị và đổi đầu mối gợi ý cho câu hỏi

Status: ready-for-agent

Blocked by: 20

Giai đoạn: P5

User story: 15, 16, 17, 26, 94, 95

**Mục tiêu.** ADMIN chọn đầu mối liên hệ theo chủ đề trên Web rồi kiểm tra cách Trợ lý giới thiệu đơn vị đó khi căn cứ thiếu thông tin.

**Phạm vi.** FR-AD-03, B-08, C-11. Bản chiếu tổ chức theo release chỉ đọc. Cho sửa thông tin vận hành và đề xuất thay đổi cơ cấu kèm nguồn. Dùng danh sách đơn vị và chủ đề sẵn có, không thêm module.

**Chủ trì và giao diện.** `admin` gọi `operations` đọc cây theo ngày, lưu thông tin vận hành theo `org_id` và ghi đề xuất. Backend cấp liên hệ cho luồng 20. `registry` đổi bản chiếu cùng release.

**Seam kiểm thử.** Seam 1 và 2. Hai release fixture có đổi tên hoặc sáp nhập. Sửa thông tin bằng REST, hỏi qua SSE, chạy job và kích hoạt bản thử đã xác minh, thử cả rollback.

## Tiêu chí nghiệm thu

- [ ] Chỉ ADMIN thao tác quản trị. Xem đúng cây tại hai mốc. Sửa tên hiển thị, thông tin liên hệ có nguồn và đầu mối theo chủ đề có audit, không đổi tên pháp lý hay ghi thẳng đồ thị.
- [ ] Khi căn cứ không chỉ định đơn vị, câu trả lời nêu đầu mối đã chọn là gợi ý. Khi có đơn vị được giao, căn cứ đó ưu tiên. Thiếu liên hệ chỉ nêu tên. Không dùng đơn vị dành riêng cho tài khoản làm căn cứ.
- [ ] Đề xuất không có căn cứ không được đưa vào cơ cấu pháp lý. Đề xuất có nguồn vẫn chờ xác minh. Dùng snapshot thử tiếp theo để chứng minh chỉ sau xác minh, phê duyệt và kích hoạt mới đổi cây. Rollback trả đúng bản chiếu cũ. Tích hợp đầu vào thật thuộc nhóm B.

## Comments
