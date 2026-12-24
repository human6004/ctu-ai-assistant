# 15: Chọn hành động khi thiếu dữ kiện, thiếu căn cứ hoặc lỗi nguồn

Status: done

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

- [x] Lỗi nguồn bắt buộc thắng cả tín hiệu ngoài phạm vi và thiếu dữ kiện, trả `UNAVAILABLE` với `source_unavailable`. Ngoài phạm vi khi nguồn bình thường trả `ABSTAIN` với `out_of_scope`.
- [x] Chỉ `CLARIFY` khi điều kiện có nguồn cần dữ kiện có thể đổi kết luận, còn lượt hỏi và chưa tìm được trong câu hỏi, state hay hai loại memory. Ưu tiên việc này trước `RETRIEVE_MORE` nếu đồng thời thiếu căn cứ.
- [x] Thiếu căn cứ từ nguồn và còn cách tìm trong hạn mức thì `RETRIEVE_MORE` đúng phần thiếu. Không yêu cầu người dùng bù văn bản thiếu. Khi hết lượt hỏi hoặc hết hạn mức, không lặp vô hạn.
- [x] Sau các bước còn khả thi, xung đột chưa giải quyết trả `PARTIAL` cho phần độc lập đủ căn cứ hoặc `ABSTAIN` với `conflict`. Chỉ `ANSWER` khi mọi Claim bắt buộc đều `SUPPORTED`, quy tắc và trích dẫn đều đạt.
- [x] Còn một phần đủ thì `PARTIAL`. Không còn phần đủ thì `ABSTAIN`, phân biệt `missing_data`, `unresolved_reference`, `insufficient_evidence`. Không dùng điểm truy xuất hoặc đánh giá của LLM để vượt kiểm tra bắt buộc.

## Comments

### 24/12/2026 · Nghiệm thu S3 trên tín hiệu tổng hợp

[Decision Policy v1](../../../src/ctu_assistant/ai/rules.py) · [Bảng 42 tình huống](../../../tests/rules/test_decision_policy.py) · [Quy tắc §6](../../../docs/AI_PIPELINE.md#6-decision-policy)

Mỗi ca gọi `decide(PolicySignals)` và so toàn bộ quyết định với kết quả viết sẵn, gồm phiên bản `1`, hành động, lý do, khóa dữ kiện, đích tìm và các Claim đủ căn cứ.

1. **AC1 đạt.** Khi lỗi nguồn, ngoài phạm vi và thiếu dữ kiện cùng xuất hiện, kết quả là `UNAVAILABLE/source_unavailable`. Bỏ lỗi nguồn thì nhận `ABSTAIN/out_of_scope`.
2. **AC2 đạt.** Kiểm riêng câu hỏi, state và hai loại memory. Khi còn lượt, hỏi dữ kiện đầu tiên có nguồn và có thể đổi kết luận, kể cả khi Claim trước cần tìm thêm.
3. **AC3 đạt.** Chọn đúng đích còn tìm được của Claim bắt buộc. Hết lượt hỏi vẫn có thể tìm. Hết hạn mức tìm hoặc hết đường tìm thì dừng.
4. **AC4 đạt.** Sau các bước khả thi, xung đột chỉ giữ phần độc lập hoặc trả `ABSTAIN/conflict`. `ANSWER` cần ít nhất một Claim bắt buộc và tất cả đều đạt kiểm tra hỗ trợ, Legal Rules, trích dẫn.
5. **AC5 đạt.** Kiểm đủ năm mức hỗ trợ, ba lý do `missing_data`, `unresolved_reference`, `insufficient_evidence` và danh sách Claim được giữ khi trả `PARTIAL`. Điểm truy xuất và ý kiến LLM không có quyền nâng quyết định.

Review phát hiện thiếu dữ kiện có thể đổi kết luận nhưng điều kiện chưa có nguồn vẫn có thể lọt qua khi các tín hiệu khác đều đạt. Đã tái hiện và sửa ở ca `unsourced-material-condition-cannot-be-asked-or-assumed`. Mã lý do dùng `Literal`.

Review độc lập lần hai phát hiện Claim chưa đủ căn cứ có đích tìm nhưng thiếu nhãn `source_gap` bị bỏ qua bước tìm và trả `ABSTAIN` dù còn hạn mức, trái AC3. Đã tái hiện và sửa ở ca `search-path-without-gap-label-is-not-skipped`: còn đích tìm là `RETRIEVE_MORE`, lý do mặc định `insufficient_evidence`. Bỏ nhãn trung gian `missing_document`, dùng thẳng mã `missing_data` của §6.6.

**Bàn giao.** Khi có nhiều lựa chọn cùng mức ưu tiên, v1 lấy theo thứ tự đầu vào. Thiếu dữ kiện người dùng khi hết lượt hỏi và không có lý do nguồn cụ thể thuộc `insufficient_evidence`. Bên gọi cung cấp các khóa đã kiểm, đánh dấu mọi Claim chịu xung đột, cập nhật hạn mức và đích còn khả thi sau mỗi bước. Ticket 16 tích hợp runtime. S3 chưa nghiệm thu API, SSE, H1 hay Graph Release thật. Giữ nguyên trạng thái PROPOSED của bảng.

**Kết quả chạy tại nhánh `codex/15-ai-rules` từ `5f8d8a8`**

- `uv run --locked pytest -q tests/rules` đạt 42/42. S3 không cần DB, LangGraph hay mô hình.
- `uv run --locked pytest -q` đạt 213/213 trong 237,02 giây, gồm các test tích hợp Docker có sẵn.
- `uv run --locked ruff check src tests`, `uv run --locked ruff format --check src tests` và `uv run --locked mypy src tests` đều qua.
- `node --test client/tests/*.unit.ts client/tests/*.test.ts` đạt 21/21.
