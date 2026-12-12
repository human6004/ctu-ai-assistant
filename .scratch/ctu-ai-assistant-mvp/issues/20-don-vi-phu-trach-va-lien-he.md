# 20: Tra đơn vị phụ trách và hướng dẫn liên hệ có căn cứ

Status: ready-for-agent

Blocked by: 16, 18

Giai đoạn: P3

User story: 12, 13, 15, 16, 17, 23, 26, 94

**Mục tiêu.** Cán bộ hỏi “Việc này do đơn vị nào phụ trách?” hoặc gặp câu trả lời chưa đủ căn cứ sẽ thấy đúng đơn vị được giao việc, đầu mối gợi ý hoặc thông báo chưa xác định.

**Phạm vi.** FR-QA-19, C-11, B-08 và E-08. Dùng lịch sử chức năng, nhiệm vụ và bản chiếu đơn vị của release thử. Dữ liệu vận hành và đầu mối theo chủ đề được chuẩn bị bằng fixture. Màn hình ADMIN quản lý đầu mối thuộc P5.

**Chủ trì và giao diện.** `ai.retrieval` tìm chức năng, nhiệm vụ hoặc điều khoản giao việc theo `as_of`. `ai.answer` kiểm căn cứ và ghi rõ loại hướng dẫn. Backend cung cấp thông tin liên hệ theo đơn vị, trả cùng kết quả REST + SSE cho `chat`.

**Seam kiểm thử.** Seam 1, hỏi trên release fixture có đơn vị đổi tên hoặc sáp nhập, nhiều đơn vị cùng được giao, một chủ đề có đầu mối và một chủ đề không có. Adapter giả cố nêu tên không có nguồn.

## Tiêu chí nghiệm thu

- [ ] Hỏi ở hai mốc khác nhau trả đúng các đơn vị có chức năng, nhiệm vụ tại từng mốc kèm trích dẫn. Nêu đủ mọi đơn vị cùng khớp. Không lấy đơn vị chỉ phục vụ tài khoản làm căn cứ pháp lý.
- [ ] Khi `PARTIAL`, `ABSTAINED`, xung đột hoặc cần diễn giải chuyên môn, ưu tiên đơn vị trong căn cứ đã kiểm, kể cả đơn vị phụ trách bước quy trình nếu có. Mỗi nhận định về trách nhiệm có Citation.
- [ ] Khi căn cứ không nêu đơn vị, dùng đầu mối theo chủ đề do ADMIN cấu hình và ghi rõ là gợi ý. Nếu không có cấu hình, nói chưa xác định được, không đoán tên.
- [ ] Chỉ đưa điện thoại, email, địa chỉ có nguồn. Thiếu hết thì chỉ nêu tên. Kết quả mở lại giữ cùng hướng dẫn, đúng loại và căn cứ. Không suy ra thẩm quyền từ thông tin liên hệ.

## Comments
