# 20: Tra đơn vị phụ trách và hướng dẫn liên hệ có căn cứ

Status: done

Blocked by: 16, 18

Giai đoạn: P3

User story: 12, 13, 15, 16, 17, 23, 26, 94

**Mục tiêu.** Cán bộ hỏi “Việc này do đơn vị nào phụ trách?” hoặc gặp câu trả lời chưa đủ căn cứ sẽ thấy đúng đơn vị được giao việc, đầu mối gợi ý hoặc thông báo chưa xác định.

**Phạm vi.** FR-QA-19, C-11, B-08 và E-08. Dùng lịch sử chức năng, nhiệm vụ và bản chiếu đơn vị của release thử. Dữ liệu vận hành và đầu mối theo chủ đề được chuẩn bị bằng fixture. Màn hình ADMIN quản lý đầu mối thuộc P5.

**Chủ trì và giao diện.** `ai.retrieval` tìm chức năng, nhiệm vụ hoặc điều khoản giao việc theo `as_of`. `ai.answer` kiểm căn cứ và ghi rõ loại hướng dẫn. Backend cung cấp thông tin liên hệ theo đơn vị, trả cùng kết quả REST + SSE cho `chat`.

**Seam kiểm thử.** Seam 1, hỏi trên release fixture có đơn vị đổi tên hoặc sáp nhập, nhiều đơn vị cùng được giao, một chủ đề có đầu mối và một chủ đề không có. Adapter giả cố nêu tên không có nguồn.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 52 liên hệ |
| Backend/Domain Owner | 20 xác định đơn vị theo căn cứ, 36 dữ liệu vận hành |
| Integration Owner | 20 đưa liên hệ và loại hướng dẫn vào kết quả lưu |
| Acceptance Owner | 20 · S1, căn cứ trước gợi ý, thiếu thì không đoán |
| Dữ liệu và điều kiện kiểm | **Thử** · đổi tên, sáp nhập, có hoặc thiếu liên hệ. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [16](16-tim-bo-sung-bon-kenh.md), [18](18-doi-tuong-va-xung-dot.md).
- Ticket phụ thuộc trực tiếp gồm [26](26-cau-hoi-nhieu-ve.md), [27](27-quy-trinh-ho-so-bieu-mau.md), [28](28-phan-hoi-va-tim-lai-can-cu.md), [36](36-co-cau-va-dau-moi.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [52](52-ui-user.md).

## Tiêu chí nghiệm thu

- [x] Hỏi ở hai mốc khác nhau trả đúng các đơn vị có chức năng, nhiệm vụ tại từng mốc kèm trích dẫn. Nêu đủ mọi đơn vị cùng khớp. Không lấy đơn vị chỉ phục vụ tài khoản làm căn cứ pháp lý.
- [x] Khi `PARTIAL`, `ABSTAINED`, xung đột hoặc cần diễn giải chuyên môn, ưu tiên đơn vị trong căn cứ đã kiểm, kể cả đơn vị phụ trách bước quy trình nếu có. Mỗi nhận định về trách nhiệm có Citation.
- [x] Khi căn cứ không nêu đơn vị, dùng đầu mối theo chủ đề do ADMIN cấu hình và ghi rõ là gợi ý. Nếu không có cấu hình, nói chưa xác định được, không đoán tên.
- [x] Chỉ đưa điện thoại, email, địa chỉ có nguồn. Thiếu hết thì chỉ nêu tên. Kết quả mở lại giữ cùng hướng dẫn, đúng loại và căn cứ. Không suy ra thẩm quyền từ thông tin liên hệ.

## Comments

### 27/12/2026 · Nghiệm thu Ticket 20 trên fixture

Nhánh `feat/20-contact-guidance` tách từ `master` tại `bf00f79`. [Kết quả, lệnh kiểm lại và giới hạn](../evidence/20/README.md) · [Ảnh chat nhận SSE thật](../evidence/20/live-chat.png) · [Ca tra đơn vị](../../../tests/api/test_responsible_unit.py) · [Ca liên hệ](../../../tests/api/test_contact_guidance.py).

- **AC1 đạt.** Ngày 31/12/2025 trả Phòng Hồ sơ cũ. Ngày 01/01/2026 trả đủ Ban Văn thư và Phòng Lưu trữ, mỗi đơn vị gắn đúng điều. Loại đơn vị chỉ có trong tài khoản.
- **AC2 đạt.** Kiểm `PARTIAL`, `ABSTAINED`, xung đột và diễn giải chuyên môn. Ưu tiên phân công có Citation, kể cả bước quy trình. Không gán chức năng chung cho bước thiếu nguồn. Chặn tên và liên hệ bịa từ adapter giả.
- **AC3 đạt.** Chỉ gợi ý khi có đầu mối đúng chủ đề trong bản chiếu của release đang giữ. Không khớp hoặc mơ hồ thì báo chưa xác định. [Ảnh gợi ý](../evidence/20/live-suggested.png) · [Ảnh chưa xác định](../evidence/20/live-unknown.png).
- **AC4 đạt.** Kiểm nguồn riêng cho từng trường. Thiếu liên hệ vẫn nêu tên. SSE và lịch sử sau F5 khớp, đổi cấu hình không đổi câu trả lời đã lưu. Không suy thẩm quyền từ liên hệ.

Pytest toàn bộ **437/437**, sau review kiểm lại **55/55** ca bị ảnh hưởng và **12/12** ca làm rõ. Playwright **229/229**, Node **21/21**, kiểm mã, kiểu, build và audit đạt. Không dùng dataset thật hoặc Local LLM. Màn ADMIN thuộc Ticket 36. Chưa commit, push hay merge.

### 27/12/2026 · Hậu kiểm sau review độc lập

Số liệu và trạng thái Git trong bình luận trước ghi nhận thời điểm tích hợp đầu.

Đạt 4/4 AC trên fixture. Đã kiểm lại phân công theo thời điểm, đồng phụ trách, điều khoản được chỉ định, điều kiện áp dụng và bước quy trình. Khi hai mức tiền xung đột, chỉ giữ phân công độc lập có căn cứ. Đã kiểm tên bịa dù adapter trả `SUPPORTED`, nguồn liên hệ, ba loại hướng dẫn và kết quả sau F5.

Pytest **475/475**, Playwright **229/229**, Node **21/21**. Ruff, mypy, ESLint, sinh SDK, build và audit đạt. [Bằng chứng và giới hạn](../evidence/20/README.md#kiểm-lại-sau-review-độc-lập). Không dùng dataset thật hay Local LLM.
