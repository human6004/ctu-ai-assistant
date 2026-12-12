# ctu-ai-assistant

## Ngôn ngữ

Trao đổi với người dùng bằng tiếng Việt.

## Tài liệu dự án

- Bản đồ tài liệu và quy ước nhãn trạng thái (CONFIRMED, PROPOSED, TBD, EXPERIMENTAL): `README.md`.
- Quyết định chưa chốt: `docs/OPEN_QUESTIONS.md`. Không tự đổi PROPOSED thành CONFIRMED khi chưa có xác nhận của người dùng.
- Dataset do tác giả xây dựng riêng: không đọc, sửa hay thiết kế lại dữ liệu trong thư mục dataset.
- Giai đoạn hiện tại chỉ có tài liệu: chưa viết source code, chưa cài dependency, không tự commit, push hay deploy.
- Bộ tài liệu là thiết kế sơ bộ do AI đề xuất, không phải thiết kế cuối cùng. Người dùng (tác giả) là người duy nhất xác nhận yêu cầu và quyết định thiết kế.
- Phân tích chi tiết bằng grill-me theo `README.md#phương-pháp-phát-triển`: đọc tài liệu liên quan trước; tự nghiên cứu vấn đề kỹ thuật; hỏi từng câu một (không hỏi theo lô), kèm phương án, ưu nhược điểm và đề xuất; phản biện khi thấy vấn đề; không hỏi lại nội dung đã CONFIRMED; cập nhật tài liệu và xử lý ảnh hưởng sau mỗi quyết định; ghi ADR cho quyết định kiến trúc quan trọng.

## Agent skills

### Issue tracker

Issue và spec lưu dưới dạng file markdown trong `.scratch/<feature-slug>/`. Xem `docs/agents/issue-tracker.md`.

### Domain docs

Single-context: một `GLOSSARY.md` và `docs/adr/` ở gốc repo. Xem `docs/agents/domain.md`.
