# 18: Đối chiếu đối tượng và phân biệt quy định chung, riêng, xung đột

Status: ready-for-agent

Blocked by: 15, 17

Giai đoạn: P3

User story: 9, 12, 13, 20, 21, 22, 23, 57, 62

**Mục tiêu.** Người hỏi thay đồng nghiệp thấy đúng nhóm đối tượng, biết quy định nào của CTU, quy định nào của đơn vị và vì sao có thể hoặc chưa thể chọn quy định áp dụng.

**Phạm vi.** FR-QA-06, FR-QA-16, FR-QA-18, E-03 và E-05. Dùng nhãn đã xác minh, điều kiện nguyên văn có nguồn gắn với phiên bản. Mã hóa điều kiện có cấu trúc và dùng LLM so điều kiện tự do vẫn EXPERIMENTAL.

**Chủ trì và giao diện.** `ai.rules` nhận dữ kiện có nguồn gốc và căn cứ do `ai.retrieval` đọc, chuyển kết quả kiểm cùng dữ kiện thiếu cho Decision Policy. `ai.answer` trình bày quy định, giả định và lý do đã kiểm trên chat.

**Seam kiểm thử.** Seam 3, bảng cùng một tình huống đổi đối tượng, mốc và thẩm quyền. Seam 1, hỏi qua hai tài khoản có hồ sơ khác nhau trên release fixture, dùng adapter giả gợi ý chọn sai quy định.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 52 giả định áp dụng |
| Backend/Domain Owner | 18 xét đối tượng và thẩm quyền, 29 cấp ngữ cảnh |
| Integration Owner | 18 nối ngữ cảnh phiên với quy tắc và giải thích |
| Acceptance Owner | 18 · S3, [S1 bắt buộc](../reviews/ticket-ownership-audit.md#nghiem-thu-18) hai tài khoản, có hỏi thay |
| Dữ liệu và điều kiện kiểm | **Thử** · S3 dùng hồ sơ có kiểu. S1 cần phiên thật từ 29. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [15](15-quyet-dinh-khi-thieu-can-cu.md), [17](17-hieu-luc-va-chuyen-tiep.md).
- Ticket phụ thuộc trực tiếp gồm [19](19-hoi-lam-ro-va-tiep-tuc.md), [20](20-don-vi-phu-trach-va-lien-he.md), [21](21-kiem-chung-toan-bo-cau-tra-loi.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [52](52-ui-user.md).
- Phối hợp ngoài DAG với [29](29-cap-va-quan-ly-tai-khoan.md).

### Acceptance Gate · Phương án B

- **S3** dùng fixture hồ sơ có kiểu, thay đổi đối tượng, đơn vị, chức danh, ngày và thẩm quyền. Có thể bắt đầu sau UI First và 15, 17.
- **S1 bắt buộc** qua REST/SSE. 29 cung cấp `user_context` thật do Backend tạo từ phiên, gồm định danh, đơn vị và chức danh. Dùng hai tài khoản đăng nhập có hồ sơ khác nhau, cùng tình huống và ca hỏi thay. Kiểm cách ly, giả định và ưu tiên đối tượng nêu rõ. Giữ release fixture và adapter gợi ý sai. Không tiêm hồ sơ từ client. Frontend không quyết quyền hay đối tượng áp dụng.
- Ghi bằng chứng riêng cho S3 và S1 trong Comments. Thiếu phiên thật thì ghi “S1 chưa kiểm”. **Chưa đạt S1 không được chuyển done**. Đây là điều kiện nghiệm thu, không thêm 29 vào phụ thuộc cứng. 19–21 vẫn chờ 18.

## Tiêu chí nghiệm thu

- [ ] Đối tượng nêu rõ trong câu hỏi thắng gợi ý hồ sơ. Nếu dùng hồ sơ hoặc ngữ cảnh mặc định ảnh hưởng kết luận thì nêu giả định. Không đồng nhất `Subject` với vai trò phần mềm. Không dùng hồ sơ hay memory làm căn cứ.
- [ ] Kiểm nhiều nhóm đối tượng, đơn vị và điều kiện tại phiên bản đang xét, trả `SATISFIED`, `NOT_SATISFIED` hoặc `UNKNOWN`. Chưa xác minh hoặc thiếu dữ kiện thì không suy đoán. Chỉ chuyển sang hỏi lại khi dữ kiện ấy có thể đổi kết luận.
- [ ] Giữ quy định chung khi ưu tiên quy định riêng phù hợp. `audience` chỉ gợi ý. Mọi tài khoản đã đăng nhập vẫn tra được mọi văn bản đã phát hành theo ADR-0002.
- [ ] Phân biệt hai quy định bổ sung nhau với hai quy định xung đột. Chỉ chọn khi đủ căn cứ về hiệu lực, chuyển tiếp, phạm vi, thẩm quyền và phân cấp. Quy tắc suy luận có nguồn, phiên bản và release, được trích dẫn cùng lý do.
- [ ] Thiếu quy tắc đã xác minh thì không mặc định bản mới, bản riêng hay cấp tổ chức cao hơn thắng. Nêu các nguồn mâu thuẫn và cảnh báo. Sau khi hết khả năng tìm, chỉ giữ phần độc lập đã kiểm hoặc trả `ABSTAINED` với `conflict`. Hướng dẫn liên hệ theo 20.

## Comments
