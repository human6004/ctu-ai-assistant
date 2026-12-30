# 25: Xóa ngay hội thoại và ngăn tiếp tục lượt đã xóa

Status: ready-for-agent

Blocked by: 22, 23, 24

Giai đoạn: P4

User story: 32, 46, 47, 48, 55, 58, 101

**Mục tiêu.** Khi người dùng xóa hội thoại, cả lịch sử và trạng thái xử lý biến mất, kể cả khi lượt đang chạy hoặc đang chờ làm rõ.

**Phạm vi.** FR-US-02, NFR-PR-01, G-01, J-03. Xóa từ danh sách hội thoại hoặc Cài đặt tài khoản. Dùng lại dấu xóa của #24 cho phạm vi hội thoại. Khi có hàng đợi #28, xóa cả nội dung lượt gắn phản hồi. Kiểm liên thông tại #44 và kiểm phục hồi bản sao cũ ở P6.

**Chủ trì và giao diện.** `conversations` kiểm chủ sở hữu trước lệnh xóa REST, phối hợp `cancel_run` và `delete_thread` trong tiến trình qua `ai.public`. Dùng lại thao tác xóa cho tác vụ dọn và phục hồi. Không đọc trực tiếp bảng checkpoint.

**Seam kiểm thử.** Seam 1, REST + SSE. Hai tài khoản trên PostgreSQL thật, adapter giả có thể trì hoãn và hủy, một run đang chờ làm rõ. Thử đọc, xuất, nối lại và resume từ client thứ hai sau xóa.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 52 xác nhận xóa, 55 chạm |
| Backend/Domain Owner | 25 xóa hội thoại, sự kiện và checkpoint |
| Integration Owner | 25 nối hai lối xóa với cùng lệnh và hủy run |
| Acceptance Owner | 25 · S1, mất ngay, không resume, giữ memory dài hạn |
| Dữ liệu và điều kiện kiểm | **Thử** · hai chủ, client thứ hai, run chờ. 44 kiểm cùng 28. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [22](22-lich-su-va-xuat-hoi-thoai.md), [23](23-hoi-noi-tiep-va-tom-tat.md), [24](24-ghi-nho-va-xoa-giua-hoi-thoai.md).
- Ticket phụ thuộc trực tiếp gồm [39](39-dong-bo-web-android.md), [44](44-don-du-lieu-het-han.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [52](52-ui-user.md), [55](55-ui-mobile.md).

Một lệnh có kiểm chủ cho cả hai lối. Kiểm xóa ngay, kết quả về muộn, xóa lại an toàn và dấu bền vững theo phương án J-03.

## Tiêu chí nghiệm thu

- [ ] Xóa ngay tin nhắn, trích dẫn đã lưu, tóm tắt, dữ kiện trong thread, checkpoint và bộ đệm SSE. Tải lại, tìm, xuất tất cả hoặc dùng định danh cũ đều không lấy lại được nội dung.
- [ ] Dừng lượt đang ghi, nhả đích release, chặn kết quả muộn. Yêu cầu làm rõ cũ không resume được và không khởi chạy lại suy luận.
- [ ] Kiểm tra tài khoản khác, kể cả ADMIN, không xóa được. Hội thoại khác và Long-term Memory vẫn nguyên vẹn, kể cả mục có nguồn từ hội thoại vừa xóa.
- [ ] Theo cơ chế PROPOSED của J-03, chỉ xác nhận khi đã ghi bền vững dấu xóa đúng chủ sở hữu, định danh hội thoại không tái sử dụng và mốc xóa, đồng thời đã xóa đủ dữ liệu. Lỗi một phần không báo thành công. Thử lại an toàn khi đích đã vắng.

## Comments
