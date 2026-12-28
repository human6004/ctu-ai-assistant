# 23: Hỏi nối tiếp sau khi hội thoại dài hoặc đổi Graph Release

Status: done

Blocked by: 19, 21

Giai đoạn: P4

User story: 10, 11, 18, 21, 22, 52, 57, 58

**Mục tiêu.** Người dùng hỏi “Thế còn giảng viên tập sự thì sao?” mà không phải nhắc lại chủ đề hay dữ kiện còn phù hợp. Câu trả lời mới dùng căn cứ hiện hành.

**Phạm vi.** FR-QA-02, FR-MM-01, FR-MM-03. Giữ Short-term Memory trong đúng hội thoại. Phân biệt câu hỏi nối tiếp với câu trả lời cho yêu cầu làm rõ đang chờ. Long-term Memory thuộc #24.

**Chủ trì và giao diện.** `runtime` phối hợp `memory` và `planning` qua `start_run` và `resume_run`. Backend chỉ cấp lượt gần đây đã kiểm quyền. Dùng lại checkpoint mã hóa của #19, một `thread_id` không chứa dữ liệu cá nhân cho mỗi hội thoại. Không chép toàn bộ lịch sử vào state.

**Seam kiểm thử.** Seam 1, REST + SSE. Dùng hội thoại ngắn và dài vượt cửa sổ ngữ cảnh thử, hai release có căn cứ khác nhau, adapter giả cho tóm tắt và viết lại. So sánh trích dẫn, giả định và câu hỏi làm rõ.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 52 hỏi nối tiếp |
| Backend/Domain Owner | 23 ngữ cảnh trong thread và tóm tắt |
| Integration Owner | 23 nối lịch sử đã kiểm quyền vào lượt mới |
| Acceptance Owner | 23 · S1, vượt cửa sổ, đổi release, truy xuất lại |
| Dữ liệu và điều kiện kiểm | **Thử** · hội thoại ngắn và dài. Giả lập tóm tắt, viết lại. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [19](19-hoi-lam-ro-va-tiep-tuc.md), [21](21-kiem-chung-toan-bo-cau-tra-loi.md).
- Ticket phụ thuộc trực tiếp gồm [25](25-xoa-hoi-thoai-va-checkpoint.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [52](52-ui-user.md).

## Tiêu chí nghiệm thu

- [x] Lượt nối tiếp được viết lại thành câu độc lập từ tóm tắt và các lượt vừa cửa sổ ngữ cảnh của profile. Giữ `user_facts` kèm lượt cung cấp, kể cả dữ kiện vừa làm rõ. Không hỏi lại dữ kiện đã biết.
- [x] Khi vượt ngưỡng token, Local LLM tóm tắt các lượt cũ. Sau khi mở lại, Trợ lý vẫn hiểu chủ đề, văn bản, dữ kiện và câu hỏi còn mở. Tóm tắt được mã hóa khi lưu và không coi kết luận cũ là sự thật.
- [x] Khi hỏi thay hoặc đính chính dữ kiện, đối tượng người dùng vừa nêu được ưu tiên. Nếu hồ sơ ảnh hưởng câu trả lời, nêu rõ giả định. Không mang dữ kiện ngắn hạn sang hội thoại khác.
- [x] Đổi active giữa hai lượt độc lập tạo run mới trên release mới, truy xuất và kiểm chứng lại qua H1. Căn cứ cũ bị rút hoặc tóm tắt sai không đủ để kết luận. Resume đúng lượt đang chờ vẫn giữ release của lượt đó.

## Comments

### 28/12/2026 · Nghiệm thu Seam 1

Nhánh `feat/23-follow-up`, gốc `53ece84`. [Bằng chứng theo từng AC](../evidence/23/README.md) · [Ảnh trình duyệt](../evidence/23/follow.png) · [Kiểm thử S1](../../../tests/api/test_follow_up.py).

- AC1 đạt. Lượt mới giữ câu gốc, viết lại câu độc lập và dùng dữ kiện gắn với ID tin làm rõ. Kiểm riêng trường hợp xếp hàng và giữ mốc ngày xét.
- AC2 đạt. Vượt cửa sổ, mở lại sau khi đổi client và giảm cửa sổ, giữ tóm tắt cùng nguồn dữ kiện. Xác minh checkpoint mã hóa và loại kết luận giả khỏi căn cứ.
- AC3 đạt. Ưu tiên đối tượng mới và đính chính, ghi giả định từ hồ sơ hoặc hội thoại. Kiểm cách ly giữa hội thoại và tài khoản.
- AC4 đạt. Ghim nguồn cũ cho resume. Run mới dùng release mới, H1 chặn mức tiền cũ kể cả khi adapter ngữ nghĩa chấp nhận.

Nghiệm thu trên fixture với adapter giả, PostgreSQL và hai Neo4j thật. Chromium kiểm làm rõ, hỏi tiếp và tải lại. Playwright toàn Web còn 1 lỗi đã tái hiện trên master tại `user.spec.ts:1629`. Chưa đánh giá Local LLM hay dữ liệu thật. Không triển khai Ticket 24.

Kết quả cuối 16/16 ca S1 Ticket 23 và 214/214 ca trong nhóm hồi quy cuối đạt. Tổng hợp nhiều lượt chạy theo ID của 584 ca Python, lần gần nhất của mỗi ca đều đạt. Ruff, mypy và 21 ca Node đạt.

### 28/12/2026 · Review độc lập trước PR

Đủ 4/4 AC trên fixture. Standards và Spec Compliance đã rà toàn bộ diff với `53ece84`, gồm bốn file mới, rồi kiểm lại các bản sửa. Không còn Blocking, Major, P1 hoặc P2. [Kết quả và giới hạn](../evidence/23/README.md).

Đã sửa cách giữ lượt chờ, phục hồi tóm tắt, đính chính, hỏi hộ và ngày xét. Nhóm cuối đạt 72/72, gồm 31 ca Ticket 23. Ruff và mypy đạt. Ca Playwright còn lỗi tại `user.spec.ts:1629` trượt giống nhau trên master và nhánh trước sửa. Giữ nguyên assertion và client. Hồi quy toàn bộ chạy trên GitHub Actions.

### 28/12/2026 · Đồng bộ PR #43 và nghiệm thu lại

Nhập `af924b6` vào [PR #42](https://github.com/human6004/ctu-ai-assistant/pull/42) không có xung đột. Kiểm lại đủ 4/4 AC trên fixture. Hai hướng review đã kiểm lại các lỗi P2 về ngày nộp khi đổi người, sửa dữ kiện, thay đổi hồ sơ và hỏi lại sau tóm tắt. Nhóm chọn lọc đạt 96/96, gồm 32 ca Ticket 23. [Bằng chứng](../evidence/23/README.md).

[CI tại 896a27c](https://github.com/human6004/ctu-ai-assistant/actions/runs/52292560301) có 9 ca gặp HTTP 429. Đã cách ly bộ đếm giữa các ca Ticket 23 trên PostgreSQL thử. Hai hướng rà lại fixture không còn lỗi mở. Chạy lại 32/32 ca đạt tại máy, giữ nguyên hạn mức và assertion.
