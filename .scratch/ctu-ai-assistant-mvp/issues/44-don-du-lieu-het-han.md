# 44: Dọn đúng hạn và loại phản hồi khi chủ sở hữu xóa hội thoại

Status: ready-for-agent

Blocked by: 25, 28

Giai đoạn: P6

User story: 46, 47, 55, 58, 60, 79, 102, 103

**Mục tiêu.** Dữ liệu hết hạn tự biến mất. Xóa hội thoại có phản hồi lập tức loại cả nội dung lượt đã gửi khỏi hàng đợi.

**Phạm vi.** G-02, E-07, NFR-PR-01. Dùng lại các lệnh xóa trong backend cho người dùng, tác vụ định kỳ và khôi phục. Phần bản lưu snapshot thuộc 45. Không thêm tiến trình hay màn hình.

**Chủ trì và giao diện.** `operations` kích hoạt dọn theo cấu hình. `conversations` xóa dữ liệu phụ thuộc và gọi `delete_thread`, `memory` dọn theo chủ sở hữu qua interface AI. Tách vòng đời SSE, vết run và audit.

**Seam kiểm thử.** Seam 1. Dùng hai chủ sở hữu, mốc giờ kiểm soát được và dữ liệu ngay trước/sau hạn. Chạy tác vụ, thử đọc, xuất, xem hàng đợi và resume qua API với từng vai trò.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | — |
| Backend/Domain Owner | 44 lịch dọn và tham chiếu, 24–25 xóa, 28 lượt chia sẻ |
| Integration Owner | 44 nối dọn với API lịch sử, hàng đợi và resume |
| Acceptance Owner | 44 · S1, sát hạn, lặp an toàn, đúng chủ, không đọc lại |
| Dữ liệu và điều kiện kiểm | **Thử** · hai chủ, đồng hồ kiểm soát. Kiểm lại khi 37 có dữ liệu. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [25](25-xoa-hoi-thoai-va-checkpoint.md), [28](28-phan-hoi-va-tim-lai-can-cu.md).
- Ticket phụ thuộc trực tiếp gồm [46](46-khoi-phuc-sau-khi-xoa.md).

Dùng lại thao tác xóa của 24, 25 và 28. Thử xóa, hết hạn và chạy lại. Khi 37 đã có dữ liệu, kiểm thêm hàng đợi, ghi chú và lịch sử xử lý sau khi xóa.

## Tiêu chí nghiệm thu

- [ ] Mặc định 180 ngày từ lần hoạt động cuối của hội thoại cho lịch sử, tóm tắt và checkpoint. Long-term Memory 365 ngày từ cập nhật cuối, vết run 90 ngày, audit 365 ngày. Đổi cấu hình làm đổi đúng tập phải dọn. Lưu lạnh audit vẫn TBD.
- [ ] Xóa theo yêu cầu có hiệu lực ngay. Cả xóa chủ động lẫn hết hạn đều loại tin nhắn, trích dẫn, checkpoint, nội dung lượt trong hàng đợi và sự kiện tạm. Không để tiếp tục run cũ. Không xóa nhầm memory còn hạn.
- [ ] Lượt có phản hồi bị xóa không còn đọc được qua API rà soát của LEGAL_OFFICER hoặc ADMIN. Dữ liệu khác, mục vừa cập nhật và tài khoản còn lại vẫn nguyên vẹn.
- [ ] Lặp lại sau lỗi một phần không phục hồi nội dung hay nhân đôi xử lý. Đối soát tham chiếu release sau dọn để xác định đúng bản lưu có thể thu hồi.

## Comments
