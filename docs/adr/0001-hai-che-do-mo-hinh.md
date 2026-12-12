# ADR-0001: Local model chạy chính, API model để test luồng

Trạng thái: **CONFIRMED** (11/12/2026)

## Bối cảnh

Đề tài là nguyên mẫu chatbot; triển khai cho trường thực hiện sau, khi hệ thống chạy ổn định ([SCOPE §5](../SCOPE.md#5-giai-đoạn-dự-án-và-triển-khai)). Trong phát triển cần kiểm tra luồng đầu-cuối khi chưa có phần cứng chạy mô hình local đủ tốt.

## Quyết định

Hệ thống có hai chế độ mô hình, chọn bằng cấu hình qua Model Provider Abstraction ([MODEL_SERVING §2](../MODEL_SERVING.md#2-model-provider-abstraction)):

- **Local model** (vLLM, Ollama, llama.cpp server): chế độ chạy chính, gồm cả khi triển khai tại trường.
- **API model** (dịch vụ mô hình bên ngoài): chỉ dùng để test luồng. Khi test, dữ liệu gửi đi không bị giới hạn bằng cơ chế kỹ thuật.

Không tự động fallback sang API model khi local model lỗi.

## Phương án đã cân nhắc

| Phương án | Lý do không chọn |
|---|---|
| Cloud chỉ dùng thử luồng, có giới hạn dữ liệu (văn bản công khai, câu hỏi tự soạn) | Tác giả chọn không giới hạn dữ liệu khi test |
| Hai chế độ ngang hàng cho mọi mục đích | API model không dùng để chạy chính |
| Hai chế độ, ở chế độ API thì retrieval chỉ dùng văn bản công khai | Không cần vì API model chỉ để test |

## Hệ quả

- Không cần code giới hạn dữ liệu cho chế độ API model.
- Rủi ro được chấp nhận: khi test bằng API model trên dataset thật, nội dung văn bản (kể cả văn bản nội bộ nếu có) được gửi tới nhà cung cấp API. Tác giả chịu trách nhiệm chọn dữ liệu khi test: chỉ dùng dữ liệu được phép gửi ra ngoài hoặc dữ liệu thử nghiệm phù hợp (bổ sung 11/12/2026, K-19).
- Số liệu hiệu năng và chất lượng dùng để kết luận cần ghi rõ chế độ và mô hình đã dùng.
