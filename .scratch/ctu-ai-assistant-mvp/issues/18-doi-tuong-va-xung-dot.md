# 18: Đối chiếu đối tượng và phân biệt quy định chung, riêng, xung đột

Status: ready-for-agent

Blocked by: 15, 17

Giai đoạn: P3

User story: 9, 12, 13, 20, 21, 22, 23, 57, 62

**Mục tiêu.** Người hỏi thay đồng nghiệp thấy đúng nhóm đối tượng, biết quy định nào của CTU, quy định nào của đơn vị và vì sao có thể hoặc chưa thể chọn quy định áp dụng.

**Phạm vi.** FR-QA-06, FR-QA-16, FR-QA-18, E-03 và E-05. Dùng nhãn đã xác minh, điều kiện nguyên văn có nguồn gắn với phiên bản. Mã hóa điều kiện có cấu trúc và dùng LLM so điều kiện tự do vẫn EXPERIMENTAL.

**Chủ trì và giao diện.** `ai.rules` nhận dữ kiện có nguồn gốc và căn cứ do `ai.retrieval` đọc, chuyển kết quả kiểm cùng dữ kiện thiếu cho Decision Policy. `ai.answer` trình bày quy định, giả định và lý do đã kiểm trên chat.

**Seam kiểm thử.** Seam 3, bảng cùng một tình huống đổi đối tượng, mốc và thẩm quyền. Seam 1, hỏi qua hai tài khoản có hồ sơ khác nhau trên release fixture, dùng adapter giả gợi ý chọn sai quy định.

## Tiêu chí nghiệm thu

- [ ] Đối tượng nêu rõ trong câu hỏi thắng gợi ý hồ sơ. Nếu dùng hồ sơ hoặc ngữ cảnh mặc định ảnh hưởng kết luận thì nêu giả định. Không đồng nhất `Subject` với vai trò phần mềm. Không dùng hồ sơ hay memory làm căn cứ.
- [ ] Kiểm nhiều nhóm đối tượng, đơn vị và điều kiện tại phiên bản đang xét, trả `SATISFIED`, `NOT_SATISFIED` hoặc `UNKNOWN`. Chưa xác minh hoặc thiếu dữ kiện thì không suy đoán. Chỉ chuyển sang hỏi lại khi dữ kiện ấy có thể đổi kết luận.
- [ ] Giữ quy định chung khi ưu tiên quy định riêng phù hợp. `audience` chỉ gợi ý. Mọi tài khoản đã đăng nhập vẫn tra được mọi văn bản đã phát hành theo ADR-0002.
- [ ] Phân biệt hai quy định bổ sung nhau với hai quy định xung đột. Chỉ chọn khi đủ căn cứ về hiệu lực, chuyển tiếp, phạm vi, thẩm quyền và phân cấp. Quy tắc suy luận có nguồn, phiên bản và release, được trích dẫn cùng lý do.
- [ ] Thiếu quy tắc đã xác minh thì không mặc định bản mới, bản riêng hay cấp tổ chức cao hơn thắng. Nêu các nguồn mâu thuẫn và cảnh báo. Sau khi hết khả năng tìm, chỉ giữ phần độc lập đã kiểm hoặc trả `ABSTAINED` với `conflict`. Hướng dẫn liên hệ theo 20.

## Comments
