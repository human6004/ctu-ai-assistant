# Lộ trình CTU AI Assistant

## Cụm 1 — Reset định hướng dự án

**Hoàn tất phần tài liệu.** Thống nhất hướng phát triển sản phẩm, gộp thiết kế, rút gọn quy tắc và bỏ kế hoạch theo ticket. [README](README.md) phân biệt rõ bản chạy hiện tại với kiến trúc mục tiêu. Mã và cấu hình vận hành giữ nguyên.

## Cụm 2 — Nền tảng AI thực tế và Agent cơ bản

**Đã chạy xuyên suốt trên laptop.** [Chế độ AI](docs/OPERATIONS.md#model-và-kho-tri-thức) dựng và kích hoạt bản trích Điều 106, 110 với embedding thật. Web hỏi qua LangGraph và LLM, mở đúng đoạn nguồn, tải lại và mở lại được. Đã thử đổi giữa Ollama và một endpoint OpenAI-compatible có xác thực, kiểm tra Web với preview tắt. [Phiên nghiên cứu qua terminal](docs/OPERATIONS.md#colab-và-gpu-riêng) nối Agent trên laptop với Qwen và XGrammar trên Colab T4. Web không dùng Colab Free.

## Cụm 3 — Quản lý tri thức

**Đã thử trên dữ liệu mô phỏng và một phần văn bản công khai CTU.** Đã nhập PDF scan 12 trang, 14,75 MB của Quyết định 25/QĐ-ĐHCT, đối chiếu ngày ký, duyệt riêng Điều 2 trong môi trường thử, dựng đồ thị và mở lại ảnh nguồn từ câu trả lời trích nguyên văn. Kết quả này chưa xác nhận các điều khác hoặc chất lượng hỏi đáp tự nhiên. Web nhập lô PDF có chữ, scan và hỗn hợp, ảnh, DOCX và JSON kèm bản gốc. Worker đọc văn bản hoặc nhận dạng chữ. Người nhập có thể kèm Markdown, đối chiếu trước hoặc cho AI phân tích ngay. LLM đề xuất thông tin, cấu trúc và liên kết theo JSON Schema. Người duyệt đối chiếu từng tài liệu, xác nhận liên kết và phát hành theo đợt. Đã kiểm sửa một điều theo ngày, giữ điều khác, nguồn cũ và khôi phục. Vẫn cần kiểm bảng, bố cục khó và sửa đổi nhiều tầng bằng tay. Xem [phạm vi hỗ trợ](docs/KNOWLEDGE_GRAPH.md).

## Cụm 4 — AI Agent

**Tạm hoãn để nâng chất lượng AI sau Cụm 5.** Nâng cấp Agent để tách và kiểm chứng nhiều ý, tìm thêm căn cứ, hỏi lại và dùng ngữ cảnh đúng người trong hội thoại. Mỗi kết luận có nguồn đã kiểm về hiệu lực và điều kiện áp dụng. Phần thiếu được nêu rõ, kết luận phụ thuộc bị giữ lại.

## Cụm 5 — Hoàn thiện sản phẩm

**Đã triển khai 5A, 5B và 5C.** Ba vai trò trên Web máy tính, chỉ USER trên Web điện thoại và Android. Chat, lịch sử và phản hồi dùng chung API. Pháp chế xử lý nội dung và chuẩn bị tri thức. ADMIN quản lý phát hành, cấu hình AI, tài khoản và nhật ký. [Vận hành](docs/OPERATIONS.md) gồm nâng cấp, quyền gửi dữ liệu và phục hồi sau xóa.
