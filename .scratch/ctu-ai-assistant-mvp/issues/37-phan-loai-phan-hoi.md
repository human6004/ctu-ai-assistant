# 37: Đi từ tổng quan pháp chế tới xử lý một phản hồi

Status: ready-for-agent

Blocked by: 28

Giai đoạn: P5

User story: 58, 67, 68, 69, 71, 79, 80, 86, 87, 103

**Mục tiêu.** LEGAL_OFFICER hoặc ADMIN mở hàng đợi từ tổng quan, phân loại lỗi và ghi cách xử lý mà không được đọc hội thoại riêng.

**Phạm vi.** J5, FR-LO-08, FR-AD-09/10. Số văn bản, release active, phản hồi đang chờ và cảnh báo cơ bản. Tóm tắt và thống kê theo lĩnh vực hoặc hiệu lực (story 86, FR-LO-06) giữ Could-have dù yêu cầu đã CONFIRMED.

**Chủ trì và giao diện.** `legal` dùng API tổng quan và hàng đợi của `conversations`, lưu phân loại, người xử lý, ghi chú và tình trạng. Lấy số liệu của bản đang phục vụ qua registry.

**Seam kiểm thử.** Seam 1. Tạo hai hội thoại nhiều lượt, gửi đúng một phản hồi, đọc trên Web với cả ba vai trò. Đổi trạng thái, tải lại và kiểm quyền đọc trực tiếp.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 53 hàng đợi chung, 54 lối vào lọc sẵn |
| Backend/Domain Owner | 37 tổng quan pháp chế, phân công và lịch sử xử lý |
| Integration Owner | 37 nối [J5](../reviews/ticket-ownership-audit.md#tich-hop-j5) với dữ liệu giới hạn của 28 |
| Acceptance Owner | 37 · S1 + Web, quyền, trạng thái, ghi chú, số chờ và lịch sử sau F5 |
| Dữ liệu và điều kiện kiểm | **Thử** · hai hội thoại, một lượt gửi, ba vai trò. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [28](28-phan-hoi-va-tim-lai-can-cu.md).
- Ticket phụ thuộc trực tiếp gồm [47](47-kiem-tra-quyen-va-an-toan.md), [50](50-doi-chieu-nghiep-vu-tren-tap-that.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [53](53-ui-legal-officer.md), [54](54-ui-admin.md).
- Phối hợp ngoài DAG với [42](42-giam-sat-tu-vet-run.md).

37 nhận dữ liệu giới hạn từ 28, nối hàng đợi duy nhất của 53 và lối vào 54 mặc định lọc mục chuyển ADMIN. Giữ bốn nhóm gồm lỗi dữ liệu, lỗi truy xuất, lỗi diễn giải và ngoài phạm vi. Lỗi dữ liệu theo 33–34, lỗi hệ thống chuyển ADMIN. Kiểm quyền từng mục và thao tác theo C-05, G-04. Sau F5 đối chiếu phân loại, nơi nhận, trạng thái, người xử lý, ghi chú, lịch sử và số chờ. Không ghi hội thoại hoặc Memory vào log.

## Tiêu chí nghiệm thu

- [ ] Tổng quan phản ánh số văn bản, đúng release, cảnh báo và số phản hồi chờ. Sau khi xử lý, trạng thái và số chờ khớp. Khi chưa có release, không giả số liệu.
- [ ] Chỉ hiện câu hỏi gốc, câu hỏi viết lại, câu trả lời, căn cứ, `release_id` và ghi chú của lượt đã gửi. Không hiện lượt lân cận, memory, checkpoint hay liên kết mở toàn bộ lịch sử. USER không xem hoặc sửa hàng đợi.
- [ ] Phân biệt lỗi dữ liệu, truy xuất, diễn giải và ngoài phạm vi. Lưu được ghi chú xử lý và người xử lý. Lỗi dữ liệu chuyển sang quy trình chỉnh sửa cho release sau, lỗi hệ thống chuyển quản trị xem xét. Không tự đổi căn cứ hoặc đăng nội dung ra kênh khác.

## Comments
