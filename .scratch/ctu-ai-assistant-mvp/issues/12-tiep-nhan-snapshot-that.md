# 12: Tiếp nhận snapshot thật theo cách bàn giao của tác giả

Status: needs-info

Blocked by: 06

Giai đoạn: P2

User story: 81, 105, 106, 110

**Mục tiêu.** Tác giả gửi một bản bàn giao thật được phép dùng và nhận báo cáo chính xác về lỗi bàn giao, phạm vi sử dụng và bản ghi bị loại.

**Phạm vi.** Chờ tác giả cung cấp mẫu đã chuẩn bị, cách bàn giao, phiên bản snapshot, manifest, hash (B-01) và cách khai báo quyền phổ biến, quyền công bố metadata (K-19). Những chi tiết này còn TBD. Nguyên tắc loại theo quyền đã CONFIRMED. Không đọc thư mục dataset, tự chọn định dạng, OCR, parse văn bản thô hoặc sửa nguồn.

**Chủ trì và giao diện.** Adapter thật trong Builder `intake` đọc bản bàn giao qua `files`, trả thông tin khái niệm hoặc lỗi cho cùng job và bộ kiểm của 06. Ánh xạ điều khoản thật ở 13, upload chờ B-06 riêng.

**Seam kiểm thử.** Seam 2 đưa bản bàn giao thật được phép qua job vào registry cô lập. Đối chiếu với danh mục bàn giao và quyền do tác giả cung cấp. Dùng bản sao thử tách biệt cho ca lỗi, giữ nguyên bản gốc.

## Tiêu chí nghiệm thu

- [ ] Nhận đúng bản bàn giao theo hợp đồng được cung cấp. Báo được phiên bản, kết quả kiểm hash và từng bản ghi được nhận, bị loại hoặc lỗi để tác giả đối chiếu.
- [ ] Phiên bản không hỗ trợ, tệp thiếu hoặc hash sai trả lỗi đúng phạm vi, job thất bại an toàn, không thay đổi active và không tự bổ sung dữ kiện.
- [ ] Nội dung hạn chế hoặc chưa xác định quyền bị loại trước ánh xạ và nhúng. Chỉ giữ metadata có quyền công bố. Không suy từ quyền nội bộ sang quyền gửi Cloud API.
- [ ] Ghi trong Comments bằng chứng chạy qua adapter thật và kết quả đối chiếu đã che thông tin nhạy cảm. Chỉ chạy fixture không đủ điều kiện hoàn tất.

## Comments
