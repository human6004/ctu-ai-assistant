# 22: Tìm, đổi tên và xuất hội thoại với trích dẫn gốc

Status: ready-for-agent

Blocked by: 11

Giai đoạn: P4

User story: 46, 48, 51, 58, 61, 103

**Mục tiêu.** Người dùng tìm lại cuộc trao đổi, biết câu trả lời dựa trên dữ liệu thời điểm nào và tải lịch sử của mình từ Cài đặt tài khoản.

**Phạm vi.** FR-US-02, G-06, E-07. Danh sách, tìm kiếm, đổi tên, đọc lại và xuất một hoặc mọi hội thoại. Xóa hội thoại thuộc #25. G-05 cấm dùng lịch sử cho đánh giá và huấn luyện.

**Chủ trì và giao diện.** `conversations` kiểm chủ sở hữu từ phiên trước khi trả lịch sử hoặc bản xuất qua REST cho `chat` và `account`. Dùng bản đã lưu và descriptor của Graph Release. Nội dung tin nhắn vẫn mã hóa khi lưu.

**Seam kiểm thử.** Seam 1, Public API. Dùng hai tài khoản, PostgreSQL thật, hai Graph Release thử nối tiếp và adapter mô hình giả có đếm lần gọi. So sánh kết quả lúc nhận, khi mở lại và khi xuất.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 52 lịch sử và tài khoản, 55 chọn lại |
| Backend/Domain Owner | 22 lịch sử, đổi tên, tìm và xuất |
| Integration Owner | 22 nối REST vào hai lối mở lịch sử và xuất |
| Acceptance Owner | 22 · S1, đủ trang, giữ nguyên Citation, không sinh lại |
| Dữ liệu và điều kiện kiểm | **Thử** · hai tài khoản, hai release, DB thật. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [11](11-tra-truc-tiep-co-trich-dan.md).
- Ticket phụ thuộc trực tiếp gồm [25](25-xoa-hoi-thoai-va-checkpoint.md), [45](45-sao-luu-va-giu-nguon.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [52](52-ui-user.md), [55](55-ui-mobile.md).

Dùng chung Lịch sử và Cài đặt. Kiểm trang cắt giữa câu hỏi và câu trả lời. Lấy đủ cặp cho Feedback, xuất đủ trang, giữ Citation của bản cũ và cảnh báo khi đổi release.

## Tiêu chí nghiệm thu

- [ ] Tìm thấy hội thoại của mình, đổi tên rồi tải lại vẫn thấy tên mới. Duyệt qua nhiều trang không lẫn tin nhắn giữa các hội thoại.
- [ ] Mở lại sau khi đổi release vẫn thấy thời điểm trả lời, `release_id`, trạng thái, nội dung và trích dẫn nguyên văn đúng phiên bản cũ. Cảnh báo dữ liệu có thể đã đổi chỉ khi release khác. Không gọi lại mô hình.
- [ ] Xuất một hội thoại chỉ chứa lịch sử đã chọn. Xuất tất cả bao phủ đủ các trang của chủ sở hữu, không kèm checkpoint, bộ đệm SSE hay Long-term Memory.
- [ ] Thử đổi định danh bằng tài khoản khác, kể cả ADMIN, không đọc, tìm, đổi tên hoặc xuất được lịch sử của chủ sở hữu. Nội dung không lọt vào log hoặc vết run.

## Comments
