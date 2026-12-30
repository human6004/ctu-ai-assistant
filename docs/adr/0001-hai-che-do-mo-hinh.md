# ADR-0001: Local model chạy chính, API model để test luồng

Trạng thái: **CONFIRMED** (11/12/2026) · Cập nhật A-06, K-17 ngày 12/12/2026 trước `to-tickets`

## Bối cảnh

Đề tài là nguyên mẫu chatbot; triển khai cho trường thực hiện sau, khi hệ thống chạy ổn định ([SCOPE §5](../SCOPE.md#5-giai-đoạn-dự-án-và-triển-khai)). Trong phát triển cần kiểm tra luồng đầu-cuối khi chưa có phần cứng chạy mô hình local đủ tốt.

## Quyết định

Hệ thống có hai chế độ mô hình, chọn bằng cấu hình qua Model Provider Abstraction ([MODEL_SERVING §2](../MODEL_SERVING.md#2-model-provider-abstraction)):

- **Local model** (vLLM, Ollama, llama.cpp server): chế độ chạy chính, gồm cả khi triển khai tại trường.
- **API model** (Cloud API) chỉ dùng để test luồng trên bộ dữ liệu thử nghiệm riêng được phép gửi ra ngoài. Điều kiện này áp dụng cho toàn bộ dữ liệu gửi đi, kể cả câu hỏi, ngữ cảnh, đoạn truy xuất và yêu cầu kiểm tra kết nối.

Không tự động fallback sang API model khi local model lỗi.

## Phương án đã cân nhắc

| Phương án | Lý do không chọn |
|---|---|
| Dùng chung dữ liệu đang phục vụ người dùng khi thử Cloud API | Có thể gửi nhầm nội dung nội bộ hoặc dữ liệu cá nhân |
| Hai chế độ ngang hàng cho mọi mục đích | API model không dùng để chạy chính |
| Kiểm quyền cloud theo từng văn bản trong retrieval | Dùng bộ thử riêng cho toàn luồng, tránh thêm cơ chế phân quyền |

## Hệ quả

- Người thử chọn cấu hình test riêng và chỉ nạp dữ liệu đã được phép gửi. Không dùng dataset chính thức, Graph Release phục vụ người dùng, hội thoại hoặc memory thật. Không cần module quản lý quyền mới.
- Cấu hình test chỉ dùng kho thử riêng. Nếu chưa có bộ thử phù hợp, dùng adapter giả hoặc local model. Có fixture trong test không đồng nghĩa được gửi fixture đó ra ngoài. Quyết định này thay nội dung A-06 và K-17 ngày 11/12/2026 về lựa chọn dữ liệu.
- Số liệu hiệu năng và chất lượng dùng để kết luận cần ghi rõ chế độ và mô hình đã dùng.
