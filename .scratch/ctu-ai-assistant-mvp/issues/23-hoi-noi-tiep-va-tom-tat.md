# 23: Hỏi nối tiếp sau khi hội thoại dài hoặc đổi Graph Release

Status: ready-for-agent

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

- [ ] Lượt nối tiếp được viết lại thành câu độc lập từ tóm tắt và các lượt vừa cửa sổ ngữ cảnh của profile. Giữ `user_facts` kèm lượt cung cấp, kể cả dữ kiện vừa làm rõ. Không hỏi lại dữ kiện đã biết.
- [ ] Khi vượt ngưỡng token, Local LLM tóm tắt các lượt cũ. Sau khi mở lại, Trợ lý vẫn hiểu chủ đề, văn bản, dữ kiện và câu hỏi còn mở. Tóm tắt được mã hóa khi lưu và không coi kết luận cũ là sự thật.
- [ ] Khi hỏi thay hoặc đính chính dữ kiện, đối tượng người dùng vừa nêu được ưu tiên. Nếu hồ sơ ảnh hưởng câu trả lời, nêu rõ giả định. Không mang dữ kiện ngắn hạn sang hội thoại khác.
- [ ] Đổi active giữa hai lượt độc lập tạo run mới trên release mới, truy xuất và kiểm chứng lại qua H1. Căn cứ cũ bị rút hoặc tóm tắt sai không đủ để kết luận. Resume đúng lượt đang chờ vẫn giữ release của lượt đó.

## Comments
