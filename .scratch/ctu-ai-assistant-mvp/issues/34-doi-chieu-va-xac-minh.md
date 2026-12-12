# 34: Đối chiếu bản dựng với tệp gốc và xử lý đề xuất chưa xác minh

Status: ready-for-agent

Blocked by: 08, 09, 33

Giai đoạn: P5

User story: 72, 73, 74, 75, 76, 77, 78, 82, 87, 107, 112

**Mục tiêu.** Trên Web, người rà soát lần từ một cảnh báo đến đoạn nguồn và lưu kết quả xác minh trước khi đưa nội dung vào release mới.

**Phạm vi.** FR-LO-04, FR-LO-05, FR-LO-07, B-07. Dùng báo cáo Builder và fixture cho J4. Đối tượng, điều kiện hoặc bước quy trình do Local LLM đề xuất phải được xác minh. Không yêu cầu triển khai phương pháp trích xuất thực nghiệm.

**Chủ trì và giao diện.** `legal` và `documents` đọc báo cáo đối chiếu qua registry, tệp gốc qua `files`. Ghi bản xác minh có nguồn và audit trong registry. Worker xuất dữ liệu staging cần đối chiếu, API không truy vấn staging.

**Seam kiểm thử.** Seam 1 và 2. Chạy job fixture với quan hệ chưa phân loại, nguyên văn sai, đề xuất chờ duyệt và bản đúng. Dùng REST kiểm quyền, đối chiếu rồi xem lại báo cáo.

## Tiêu chí nghiệm thu

- [ ] Trên fixture đủ quan hệ, Builder chạy đủ 8 câu hỏi năng lực KNOWLEDGE_GRAPH §9 bằng truy vấn đăng ký, đối chiếu từng kết quả và nguồn với kỳ vọng. So hai bản có tác động mới và mất quan hệ, hiển thị đúng diff. Kết quả này chỉ xác minh hành vi thử.

- [ ] LEGAL_OFFICER và ADMIN thấy cấu trúc điều khoản, dòng thời gian phiên bản, tác động vào/ra, điều khoản chuyển tiếp và liên kết căn cứ, dẫn chiếu, hướng dẫn, sửa đổi, thay thế, bãi bỏ. USER không đọc báo cáo.
- [ ] Từ lỗi mở được vị trí đoạn nguồn trong đúng tệp. Nhãn chưa ánh xạ, đích chưa xác định, thiếu nguồn và quan hệ chưa kiểm đều có cảnh báo, không cho suy luận như dữ liệu đã xác minh.
- [ ] Chấp nhận có căn cứ hoặc bác đề xuất, lưu người, lúc và kết quả để xem lại. Chưa duyệt hoặc bị bác không được dùng để kết luận. Không sửa release đã dựng. Kiểm lại trên snapshot thử kế tiếp, giữ riêng tích hợp thật B-06.
- [ ] Xác minh một nội dung không tự duyệt toàn release. Tình trạng chờ phát hành còn nguyên tới khi bản đã duyệt thực sự được kích hoạt.

## Comments
