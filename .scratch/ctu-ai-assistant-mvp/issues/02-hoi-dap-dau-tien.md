# 02: Hỏi Trợ lý làm được gì và nhận tiến trình thật trên Web

Status: ready-for-agent

Blocked by: 01

Giai đoạn: P1

User story: 2, 3, 4, 14, 34, 35, 36, 58, 70, 113

**Mục tiêu.** Người đã đăng nhập gửi một câu tiếng Việt về khả năng của Trợ lý, xem tiến trình và đọc lại kết quả đã lưu, kể cả khi chưa có đồ thị.

**Phạm vi.** FR-QA-01, FR-QA-14, ADR-0003/0004. Chỉ lời chào, giới thiệu khả năng và xử lý an toàn khi thiếu nguồn. Giới hạn đầu vào. Backend tạo `user_context` từ phiên, quản lý lịch sử và SSE. AI tối giản bằng LangGraph, không dùng HTTP nội bộ.

**Chủ trì và giao diện.** `conversations` gọi `ai.public.start_run` trong tiến trình, `runtime` dùng `ChatModelPort`. `chat` gửi tin qua REST, đọc SSE có xác thực bằng `fetch`. Tái dùng hỗ trợ SSE sẵn có và kiểu sự kiện OpenAPI, tắt buffering của proxy.

**Seam kiểm thử.** Seam 1. HTTP và SSE thật qua proxy trên PostgreSQL testcontainers. Lắp adapter giả trả kịch bản hợp lệ, lỗi, chậm và nội dung không an toàn. Không thay cả AI, không dựng Graph Release giả.

## Tiêu chí nghiệm thu

- [ ] Mọi vai trò tạo được hội thoại riêng. POST với `Idempotency-Key` trả `202` và `run_id`. Không nhận chủ sở hữu, thread hay đích từ client. Ghi tuần tự cùng thread.
- [ ] SSE có ID tăng dần, `run.started`, `progress` đúng giai đoạn và `heartbeat` khi cần. Chỉ phát `answer.delta` sau khi kiểm toàn bộ câu trả lời an toàn. Client nối thêm, escape HTML/Markdown. Không phát token thô hay cho phép thu hồi.
- [ ] Lưu nội dung tin nhắn mã hóa, trạng thái, lý do, câu hỏi viết lại nếu có và profile trước `run.completed`. Tải lại trả cùng kết quả. Không ghi nội dung vào log JSON hay vết run PostgreSQL. Gắn `request_id`, đo thời điểm tiến trình đầu, nội dung đầu và kết thúc từ lượt đầu tiên.
- [ ] Không tạo `release_id` bịa, giá trị rỗng ở P1 là PROPOSED. Yêu cầu cần nguồn chưa sẵn sàng trả `UNAVAILABLE`, lời chào an toàn trả `ANSWERED`, ngoài phạm vi rõ ràng trả `ABSTAINED` kèm `out_of_scope`. Không dùng Internet hoặc trí nhớ LLM làm căn cứ.
- [ ] Lỗi không thể khôi phục có `error` theo Problem Details, không báo lưu thành công khi ghi thất bại. Tài khoản khác không đọc được run hoặc stream.

## Comments
