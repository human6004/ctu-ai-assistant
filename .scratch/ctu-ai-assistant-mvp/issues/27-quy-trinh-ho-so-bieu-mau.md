# 27: Hướng dẫn thủ tục, hồ sơ và biểu mẫu theo căn cứ

Status: ready-for-agent

Blocked by: 19, 20, 21

Giai đoạn: P4

User story: 5, 9, 12, 15, 16, 24, 25, 26, 37

**Mục tiêu.** Người hỏi biết cần làm gì, chuẩn bị hồ sơ nào, nộp cho ai và biểu mẫu nào còn cần kiểm tra.

**Phạm vi.** FR-QA-07 tối thiểu, E-06 và B-10 ở mức khái niệm CONFIRMED. Trả lời từ điều khoản hoặc bước có nguồn đã xác minh. Không yêu cầu mô hình hóa toàn bộ quy trình, mã hóa điều kiện EXPERIMENTAL hoặc quyết định cách trích bảng của dataset.

**Chủ trì và giao diện.** `retrieval` đọc căn cứ của quy trình và biểu mẫu theo `as_of` từ release đã ghim. `answer` áp dụng H1 và gắn trích dẫn, cảnh báo, hướng dẫn liên hệ qua hợp đồng trả lời chung cho `chat`.

**Seam kiểm thử.** Seam 1, REST + SSE. Release fixture có quy trình chia bước, đoạn không có bước rõ, phụ lục, biểu mẫu thay thế và mẫu chưa rõ hiệu lực. Adapter giả sinh cả câu đúng lẫn câu bỏ sót thành phần hồ sơ.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 52 các bước, hồ sơ và biểu mẫu |
| Backend/Domain Owner | 27 quy trình và hiệu lực biểu mẫu |
| Integration Owner | 27 nối căn cứ từng bước và cảnh báo vào chat |
| Acceptance Owner | 27 · S1, thiếu bước, mẫu bị thay, hiệu lực chưa rõ |
| Dữ liệu và điều kiện kiểm | **Thử** · quy trình, phụ lục và mẫu thay thế. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [19](19-hoi-lam-ro-va-tiep-tuc.md), [20](20-don-vi-phu-trach-va-lien-he.md), [21](21-kiem-chung-toan-bo-cau-tra-loi.md).
- Ticket phụ thuộc trực tiếp gồm [50](50-doi-chieu-nghiep-vu-tren-tap-that.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [52](52-ui-user.md).

## Tiêu chí nghiệm thu

- [ ] Chỉ nêu các bước, thứ tự, hồ sơ, đơn vị thực hiện, nơi nhận và thời hạn được căn cứ hỗ trợ. Mỗi nhận định có trích dẫn. Điều kiện rẽ nhánh thiếu dữ kiện có thể đổi hướng dẫn thì hỏi làm rõ.
- [ ] Nguồn không nêu bước rõ ràng thì trích nguyên văn. Bước do LLM đề xuất chưa xác minh không được dùng làm quy định. Nếu còn thiếu bước hoặc thành phần hồ sơ sau kiểm chứng, ghi rõ danh sách chưa đầy đủ và hướng dẫn liên hệ.
- [ ] Phân biệt phụ lục chứa quy định với Form. Kiểm nguồn, phiên bản, quan hệ thay thế và hiệu lực riêng của mẫu. Không suy hiệu lực từ văn bản gốc hoặc biến mẫu được dùng thành mẫu bắt buộc khi thiếu căn cứ.
- [ ] Mẫu chưa xác định nguồn hoặc hiệu lực được đánh dấu và cảnh báo, không dùng để kết luận nghĩa vụ. Khi trích nội dung hướng dẫn có nguồn của mẫu, nêu rõ căn cứ là biểu mẫu. Nguồn bắt buộc không đọc được trả `UNAVAILABLE`.

## Comments
