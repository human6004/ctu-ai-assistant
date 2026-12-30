# Lộ trình CTU AI Assistant

## Cụm 1 — Reset định hướng dự án

**Hoàn tất phần tài liệu.** Thống nhất hướng phát triển sản phẩm, gộp thiết kế, rút gọn quy tắc và bỏ kế hoạch theo ticket. [README](README.md) phân biệt rõ bản chạy hiện tại với kiến trúc mục tiêu. Mã và cấu hình vận hành giữ nguyên.

## Cụm 2 — Nền tảng AI thực tế và Agent cơ bản

**Đã chạy xuyên suốt trên laptop.** [Chế độ AI](docs/OPERATIONS.md#model-và-kho-tri-thức) dựng và kích hoạt bản trích Điều 106, 110 với embedding thật. Web hỏi qua LangGraph và LLM, mở đúng đoạn nguồn, tải lại và mở lại được. Đã thử đổi giữa Ollama và một endpoint OpenAI-compatible có xác thực, kiểm tra Web với preview tắt. [Phiên nghiên cứu qua terminal](docs/OPERATIONS.md#colab-và-gpu-riêng) nối Agent trên laptop với Qwen và XGrammar trên Colab T4. Web không dùng Colab Free.

## Cụm 3 — Quản lý tri thức

**Chưa triển khai trọn luồng.** Cho thầy cô và người được phân công tải PDF, Word, ảnh, chạy OCR khi cần, sửa bản trích và xác nhận quan hệ. Người duyệt thấy thay đổi so với bản trước. KG Builder dựng và kiểm tra bản mới để quản trị viên có thể phát hành, tra theo ngày và quay lại bản cũ an toàn.

## Cụm 4 — AI Agent

**Tiếp tục từ vòng lặp cơ bản của Cụm 2.** Nâng cấp Agent để tách và kiểm chứng nhiều ý, tìm thêm căn cứ, hỏi lại và dùng ngữ cảnh đúng người trong hội thoại. Mỗi kết luận có nguồn đã kiểm về hiệu lực và điều kiện áp dụng. Phần thiếu được nêu rõ, kết luận phụ thuộc bị giữ lại.

## Cụm 5 — Hoàn thiện sản phẩm

**Chưa hoàn tất.** Nối các màn hình còn dùng mẫu với API, kiểm tra Web và Android trên cùng hội thoại, hoàn thiện quản trị, phản hồi và quyền riêng tư. Người dùng kiểm soát được dữ liệu cả sau khôi phục. Dọn mã dư thừa khi đã kiểm tra đường thay thế.
