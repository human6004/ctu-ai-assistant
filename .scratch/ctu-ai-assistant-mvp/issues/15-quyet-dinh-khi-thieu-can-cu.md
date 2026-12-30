# 15: Chọn hành động khi thiếu dữ kiện, thiếu căn cứ hoặc lỗi nguồn

Status: ready-for-agent

Blocked by: None

Giai đoạn: P3

User story: 9, 12, 13, 14, 23, 27, 35, 36, 113

**Mục tiêu.** Với cùng tình huống, Trợ lý luôn phân biệt lúc cần hỏi người dùng, lúc phải tìm thêm và lúc phải dừng. Có thể kiểm ngay kết quả và lý do cho từng tình huống.

**Phạm vi.** FR-QA-09, FR-QA-10, FR-QA-13. F-03 và F-05 là CONFIRMED. Bảng có phiên bản, thứ tự và tên mã theo AI_PIPELINE §6 là PROPOSED. Dùng tín hiệu tổng hợp, chưa cần Graph Release. Các lát 16, 18, 19 và 21 kiểm kết quả qua API.

**Chủ trì và giao diện.** `ai.rules` nhận tín hiệu hỗ trợ từng Claim (`SUPPORTED`, `PARTIALLY_SUPPORTED`, `UNSUPPORTED`, `CONFLICTED`, `UNKNOWN`), Legal Rules, trích dẫn, xung đột, dữ kiện thiếu, lỗi và Budget còn lại. Trả quyết định, lý do, dữ kiện cần hỏi hoặc mục tiêu cần tìm cho `runtime`.

**Seam kiểm thử.** Seam 3, bảng ca thử độc lập gồm tín hiệu đồng thời và kết quả mong đợi. Không DB, LangGraph hoặc mô hình. So kết quả và phiên bản quy tắc, không kiểm thứ tự gọi hàm.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | — |
| Backend/Domain Owner | 15 Decision Policy, bảng hành động |
| Integration Owner | 16 đưa Policy vào runtime lần đầu |
| Acceptance Owner | 15 · S3, ưu tiên tín hiệu, thiếu căn cứ, hết Budget |
| Dữ liệu và điều kiện kiểm | **Thử** · bảng có phiên bản, không cần I/O, DB hay model. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Không có ticket chặn trực tiếp.
- Ticket phụ thuộc trực tiếp gồm [16](16-tim-bo-sung-bon-kenh.md), [18](18-doi-tuong-va-xung-dot.md).

## Tiêu chí nghiệm thu

- [ ] Lỗi nguồn bắt buộc thắng cả tín hiệu ngoài phạm vi và thiếu dữ kiện, trả `UNAVAILABLE` với `source_unavailable`. Ngoài phạm vi khi nguồn bình thường trả `ABSTAIN` với `out_of_scope`.
- [ ] Chỉ `CLARIFY` khi điều kiện có nguồn cần dữ kiện có thể đổi kết luận, còn lượt hỏi và chưa tìm được trong câu hỏi, state hay hai loại memory. Ưu tiên việc này trước `RETRIEVE_MORE` nếu đồng thời thiếu căn cứ.
- [ ] Thiếu căn cứ từ nguồn và còn cách tìm trong hạn mức thì `RETRIEVE_MORE` đúng phần thiếu. Không yêu cầu người dùng bù văn bản thiếu. Khi hết lượt hỏi hoặc hết hạn mức, không lặp vô hạn.
- [ ] Sau các bước còn khả thi, xung đột chưa giải quyết trả `PARTIAL` cho phần độc lập đủ căn cứ hoặc `ABSTAIN` với `conflict`. Chỉ `ANSWER` khi mọi Claim bắt buộc đều `SUPPORTED`, quy tắc và trích dẫn đều đạt.
- [ ] Còn một phần đủ thì `PARTIAL`. Không còn phần đủ thì `ABSTAIN`, phân biệt `missing_data`, `unresolved_reference`, `insufficient_evidence`. Không dùng điểm truy xuất hoặc đánh giá của LLM để vượt kiểm tra bắt buộc.

## Comments
