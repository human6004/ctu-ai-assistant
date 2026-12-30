# 17: Tra đúng phiên bản khi quy định thay đổi hoặc có chuyển tiếp

Status: ready-for-agent

Blocked by: 08, 11

Giai đoạn: P3

User story: 5, 6, 7, 8, 38, 39, 45

**Mục tiêu.** Cán bộ hỏi về sự việc đã xảy ra hoặc dùng cụm từ cũ vẫn nhận đúng điều khoản theo thời điểm và biết lúc nào cần bổ sung mốc thời gian.

**Phạm vi.** FR-QA-05, E-01, E-02, E-04, E-07. Nhận diện và trích điều khoản chuyển tiếp ở mức tối thiểu. Không tự động mã hóa điều kiện tự do. Việc nêu ngày trong mọi câu trả lời pháp lý (story 6, FR-QA-17) vẫn PROPOSED.

**Chủ trì và giao diện.** `ai.rules` và `ai.retrieval` chọn `LegalUnitVersion` từ `LegalUnit`, `LegalEffect`, `TransitionRule` và ngày của lượt. Trả căn cứ, lý do hoặc dữ kiện thiếu cho `runtime` và thẻ trích dẫn. Dùng cùng quy tắc cho tra cứu độc lập.

**Seam kiểm thử.** Seam 3 kiểm bảng thời gian trên căn cứ cấu trúc. Seam 1 kiểm hỏi đáp với release fixture, adapter mô hình giả và ngày hỏi kiểm soát được. Đối chiếu nguyên văn và phiên bản đã lưu.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 52 ngày và căn cứ |
| Backend/Domain Owner | 17 hiệu lực, phiên bản và chuyển tiếp |
| Integration Owner | 17 nối ngày xét với Citation và cảnh báo |
| Acceptance Owner | 17 · S3+S1, hai mốc, biên chưa rõ, đọc lại |
| Dữ liệu và điều kiện kiểm | **Thử** · thời điểm có kiểm soát và release thử. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [08](08-doi-chieu-quan-he-phap-ly.md), [11](11-tra-truc-tiep-co-trich-dan.md).
- Ticket phụ thuộc trực tiếp gồm [18](18-doi-tuong-va-xung-dot.md), [32](32-tra-cuu-va-mo-nguon.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [52](52-ui-user.md).

## Tiêu chí nghiệm thu

- [ ] Ưu tiên ngày áp dụng người dùng nêu, sau đó `event_date`, mặc định ngày hỏi. Đổi ngày ban hành, ngày ghi nhận hoặc ngày kích hoạt release không tự đổi mốc xét.
- [ ] Với một khoản bị sửa, hai ngày trước và sau trả đúng hai phiên bản, khoản khác vẫn giữ nguyên. Kiểm thêm đánh số lại, thay thế hoặc bãi bỏ toàn văn, hết thời hạn, nhiều lần tạm ngưng rồi tiếp tục. Đính chính chưa xác minh không tự đổi hiệu lực.
- [ ] Từ khóa chỉ khớp phiên bản cũ vẫn tìm ra đơn vị pháp luật, trả phiên bản áp dụng và ghi chú khác biệt. Nội dung ghép chưa xác minh phải trích cả khoản gốc và khoản sửa đổi, không lấy bản ghép làm căn cứ.
- [ ] Quy chế kèm quyết định ưu tiên hiệu lực riêng, chỉ kế thừa khi có căn cứ rõ. Thiếu hoặc mâu thuẫn nguồn, phạm vi tác động chưa xác định hay trúng biên `effective_to` chưa chốt (TBD) trả `UNKNOWN` cho phần bị ảnh hưởng.
- [ ] Trích đúng điều khoản chuyển tiếp và lý do nếu đủ căn cứ tiếp tục dùng phiên bản cũ. Thiếu ngày nộp hồ sơ có thể đổi kết luận thì nêu đúng dữ kiện cần làm rõ, không tự chọn bản mới. Luồng trả lời làm rõ thuộc 19.

## Comments
