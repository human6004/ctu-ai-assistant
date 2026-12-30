# 26: Trả lời từng vế và chỉ rõ phần thiếu căn cứ

Status: ready-for-agent

Blocked by: 19, 20, 21

Giai đoạn: P4

User story: 3, 4, 5, 9, 10, 12, 13, 15, 19, 36, 115

**Mục tiêu.** Với câu hỏi J2 về thanh toán vượt giờ và quy đổi giờ nghiên cứu, người dùng nhận từng phần có căn cứ, biết phần nào chưa đủ và nên liên hệ đâu.

**Phạm vi.** FR-QA-12, FR-QA-13, FR-QA-20. F-07 CONFIRMED dùng Template Planner theo ý định. Tận dụng LangGraph, có thể dùng `graphlib.TopologicalSorter` (PROPOSED). LLM Planner, Evidence Judge và H3 vẫn EXPERIMENTAL. Không cần triển khai các biến thể hoặc Specialist đầy đủ.

**Chủ trì và giao diện.** `planning` chuyển ý định thành kế hoạch có kiểu qua Task Schema, Task Registry và Plan Validator. `runtime` thực thi với Budget chung, dùng lại Retrieval, Decision Policy, Legal Rules và Answer Verifier. Client nhận tiến trình và kết quả qua SSE.

**Seam kiểm thử.** Seam 2 → seam 1. Từ snapshot fixture, chạy job Builder thật trên PostgreSQL và Neo4j cô lập, kiểm staging, cho LEGAL_OFFICER xác nhận rồi ADMIN kích hoạt qua API. Gửi câu nhiều vế qua REST, đối chiếu SSE với kết quả lưu. Dùng adapter giả sau các port mô hình, không thay Planner, Retrieval, Policy hay Verifier.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 52 kết quả theo vế |
| Backend/Domain Owner | 26 lập và kiểm kế hoạch nhiều vế |
| Integration Owner | 26 kiểm J2 từ job Builder qua phê duyệt tới SSE |
| Acceptance Owner | 26 · S2→S1, sai số và sai nghĩa, giữ Claim đúng |
| Dữ liệu và điều kiện kiểm | **Thử** · Builder và DB thật, adapter giả, không thay Planner. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [19](19-hoi-lam-ro-va-tiep-tuc.md), [20](20-don-vi-phu-trach-va-lien-he.md), [21](21-kiem-chung-toan-bo-cau-tra-loi.md).
- Ticket phụ thuộc trực tiếp gồm [42](42-giam-sat-tu-vet-run.md), [50](50-doi-chieu-nghiep-vu-tren-tap-that.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [52](52-ui-user.md).

## Tiêu chí nghiệm thu

- [ ] Kế hoạch bao phủ đủ vế, đúng đầu vào, đầu ra, tiêu chí hoàn thành và công cụ đã đăng ký. Chặn nhiệm vụ không có schema đầu ra, phụ thuộc thiếu hoặc vòng. Không phát kết luận từ kế hoạch lỗi. Câu đơn vẫn đi đường trực tiếp.
- [ ] Hai nhóm căn cứ độc lập được tìm song song khi hạn mức cho phép. Nhiệm vụ phụ thuộc chờ đủ đầu vào. Thiếu chức danh cần thiết thì hỏi làm rõ. Khi tìm thêm hoặc lập kế hoạch lại, chỉ dùng lại kết quả còn đúng đầu vào, ngày và release.
- [ ] Hai vế đủ căn cứ cho `ANSWERED` với trích dẫn riêng. Nếu sau vòng lặp chỉ một vế đủ, trả `PARTIAL`, chỉ rõ vế thiếu và hướng dẫn liên hệ. Cờ thử nghiệm tắt vẫn chạy Template Planner và H1. Nếu đã có LLM Planner, kế hoạch lỗi chỉ được sửa trong hạn mức hoặc quay lại Template Planner. Thành phần không bắt buộc lỗi thì cảnh báo và tiếp tục phần độc lập an toàn.
- [ ] Giữ một Claim đúng làm đối chứng. Hai ca riêng cho Claim còn lại gồm sai số liệu và đúng số nhưng sai nghĩa. Cho lỗi lặp tới hết hạn mức sửa. Cả hai ca chỉ phát và lưu phần đúng dưới `PARTIAL`, Citation trỏ đúng phiên bản và nguyên văn. Không `answer.delta` trước khi toàn bộ phần giữ lại đạt H1.
- [ ] Hủy môi trường thử sau kiểm tra. Fixture, snapshot, index và release thử không xuất hiện trong kho phục vụ, image chạy thật, dataset hay bản sao lưu vận hành. Không gửi Cloud API. Ca này chỉ kiểm hành vi.

## Comments
