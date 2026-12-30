# 16: Tìm thêm căn cứ theo bốn kênh và giải thích dẫn chiếu còn thiếu

Status: ready-for-agent

Blocked by: 08, 11, 15

Giai đoạn: P3

User story: 2, 5, 12, 13, 14, 27, 36, 113, 115

**Mục tiêu.** Cán bộ hỏi bằng thuật ngữ tiếng Việt. Khi nguồn đầu chưa đủ, Trợ lý lần theo dẫn chiếu trong release, chỉ trả phần đã kiểm và chỉ ra văn bản cần tra thêm.

**Phạm vi.** FR-QA-03, FR-QA-04, FR-QA-10, FR-QA-13, NFR-SC-02. Dùng Full-text theo F-06 và traversal một bước. Gộp RRF theo đề xuất, không chốt `k`, top-K, mẫu traversal thật hoặc giá trị Budget. Biến thể Full-text và reranker vẫn EXPERIMENTAL.

**Chủ trì và giao diện.** `ai.runtime` nối Decision Policy với `ai.retrieval` và `ai.answer` qua `start_run`. Dùng index của Builder, câu truy vấn đăng ký và allowlist có phiên bản. Cờ chỉ áp dụng cho thành phần đã triển khai.

**Seam kiểm thử.** Seam 1, đặt một căn cứ chỉ tìm được qua cụm từ và một căn cứ khác qua cạnh cho phép trong release fixture. Dùng vector ổn định, phản hồi và lỗi có kịch bản qua adapter giả. Kiểm SSE, kết quả lưu và vết kỹ thuật.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 52 kết quả và lý do |
| Backend/Domain Owner | 16 truy xuất bốn kênh và Budget |
| Integration Owner | 16 nối 15 với truy xuất, câu trả lời và SSE |
| Acceptance Owner | 16 · S1, cạn hạn mức, thiếu nguồn, PARTIAL |
| Dữ liệu và điều kiện kiểm | **Thử** · index Neo4j thật, vector và lỗi có kịch bản. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [08](08-doi-chieu-quan-he-phap-ly.md), [11](11-tra-truc-tiep-co-trich-dan.md), [15](15-quyet-dinh-khi-thieu-can-cu.md).
- Ticket phụ thuộc trực tiếp gồm [20](20-don-vi-phu-trach-va-lien-he.md), [21](21-kiem-chung-toan-bo-cau-tra-loi.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [52](52-ui-user.md).

Nối Policy của 15 vào runtime. Phân biệt PARTIAL, thiếu căn cứ và lỗi nguồn qua SSE, lịch sử và giao diện 52.

## Tiêu chí nghiệm thu

- [ ] Đường tìm kết hợp dùng Exact, Vector, Full-text và Graph Traversal. Kiểm analyzer đã khai báo trên Neo4j thật, tách âm tiết, giữ dấu, không bỏ từ dừng, ưu tiên cụm từ. Không sửa nguyên văn.
- [ ] Tìm trên mọi phiên bản, gộp theo `LegalUnit` bằng hạng RRF, đọc lại phiên bản tại `as_of` kèm tiêu đề, chương, điều cha, khoảng hiệu lực và đoạn nguồn. Khớp nhiều kênh không tạo trích dẫn trùng. Cạnh ngoài allowlist và Cypher tự sinh không được chạy.
- [ ] Thiếu căn cứ kích hoạt tìm bổ sung có mục tiêu. Tìm được thì kiểm H1 và trả lời. Đã hết đường tìm thì chỉ nêu dẫn chiếu xác minh được, khuyên tra bản chính thức, không bịa nội dung đích.
- [ ] Kiểm các ca `PARTIAL`, `ABSTAINED` với từng lý do `missing_data`, `unresolved_reference`, `insufficient_evidence` và `out_of_scope`. Lỗi nguồn bắt buộc là `UNAVAILABLE`. Trạng thái, lý do và phiên bản Decision Policy khớp kết quả lưu và vết run.
- [ ] Kiểm Budget chung trước mỗi công cụ và lần suy luận, giới hạn vòng, lượt gọi, song song, độ sâu, ứng viên từng kênh, token vào/ra, sinh lại, hỏi lại và thời gian. Thử cạn hạn mức, không phát nội dung chưa kiểm. Các giá trị ngoài mặc định traversal một bước vẫn TBD.
- [ ] Nếu đã có reranker, dùng `RerankerPort` giả kiểm tắt hoặc lỗi vẫn giữ RRF. Tắt biến thể Full-text trả về F-06. Không yêu cầu triển khai các thử nghiệm.

## Comments
