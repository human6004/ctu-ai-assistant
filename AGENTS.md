# ctu-ai-assistant

## Ngôn ngữ

Trao đổi với người dùng bằng tiếng Việt.

## Tài liệu dự án

- Bản đồ tài liệu và quy ước nhãn trạng thái (CONFIRMED, PROPOSED, TBD, EXPERIMENTAL): `README.md`.
- Quyết định chưa chốt: `docs/OPEN_QUESTIONS.md`. Không tự đổi PROPOSED thành CONFIRMED khi chưa có xác nhận của người dùng.
- Dataset do tác giả xây dựng riêng: không đọc, sửa hay thiết kế lại dữ liệu trong thư mục dataset.
- Giai đoạn hiện tại là lập trình theo 50 ticket sau khi hoàn thành spec và thiết kế hệ thống. Được viết mã nguồn, cài dependency cần thiết và chạy kiểm thử trong phạm vi ticket được giao. Không tự commit, push hay deploy.
- Khi bắt đầu, chuyển ticket sang `in-progress`. Chỉ chuyển sang `done` sau khi đạt đủ tiêu chí nghiệm thu và ghi kết quả, bằng chứng vào `## Comments`. Với ticket có giao diện, kiểm tra trên trình duyệt.
- Đọc spec, CODEBASE_DESIGN, ADR và tài liệu liên quan trước khi triển khai. Chỉ tác giả được xác nhận yêu cầu và thay đổi quyết định CONFIRMED. Chủ động xử lý chi tiết kỹ thuật nhỏ trong phạm vi ticket.
- Khi cần phân tích quyết định thiết kế còn mở, dùng grill-me theo `README.md#phương-pháp-phát-triển`: đọc tài liệu liên quan trước; tự nghiên cứu vấn đề kỹ thuật; hỏi từng câu một (không hỏi theo lô), kèm phương án, ưu nhược điểm và đề xuất; phản biện khi thấy vấn đề; không hỏi lại nội dung đã CONFIRMED; cập nhật tài liệu và xử lý ảnh hưởng sau mỗi quyết định; ghi ADR cho quyết định kiến trúc quan trọng.

## Agent skills

### Issue tracker

Issue và spec lưu dưới dạng file markdown trong `.scratch/<feature-slug>/`. Xem `docs/agents/issue-tracker.md`.

### Domain docs

Single-context: một `GLOSSARY.md` và `docs/adr/` ở gốc repo. Xem `docs/agents/domain.md`.
