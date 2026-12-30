# Lộ trình CTU AI Assistant

## Cụm 1 — Reset định hướng dự án

**Hoàn tất phần tài liệu.** Thống nhất hướng phát triển sản phẩm, gộp thiết kế, rút gọn quy tắc và bỏ kế hoạch theo ticket. [README](README.md) phân biệt rõ bản chạy hiện tại với kiến trúc mục tiêu. Mã và cấu hình vận hành giữ nguyên.

## Cụm 2 — Nền tảng AI thực tế

**Chưa triển khai tích hợp.** Nối Local LLM, embedding, hai đích Neo4j, kho tệp và worker với API. Dùng một nguồn được phép phổ biến, đã đối chiếu và duyệt. Người dùng Web hỏi nguyên văn hoặc diễn đạt khác, mở đúng đoạn nguồn từ câu trả lời và vẫn đối chiếu được sau khi tải lại.

## Cụm 3 — Quản lý tri thức

**Chưa triển khai trọn luồng.** Cho thầy cô và người được phân công tải PDF, Word, ảnh, chạy OCR khi cần, sửa bản trích và xác nhận quan hệ. Người duyệt thấy thay đổi so với bản trước. KG Builder dựng và kiểm tra bản mới để quản trị viên có thể phát hành, tra theo ngày và quay lại bản cũ an toàn.

## Cụm 4 — AI Agent

**Chưa triển khai cách điều phối mới.** Một Agent chọn công cụ theo từng ý, tìm thêm căn cứ, hỏi lại và dùng ngữ cảnh đúng người trong hội thoại. Mỗi kết luận có nguồn đã kiểm về hiệu lực và điều kiện áp dụng. Phần thiếu được nêu rõ, kết luận phụ thuộc bị giữ lại.

## Cụm 5 — Hoàn thiện sản phẩm

**Chưa hoàn tất.** Nối các màn hình còn dùng mẫu với API, kiểm tra Web và Android trên cùng hội thoại, hoàn thiện quản trị, phản hồi và quyền riêng tư. Người dùng kiểm soát được dữ liệu cả sau khôi phục. Dọn mã dư thừa khi đã kiểm tra đường thay thế.
