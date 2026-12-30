# ADR-0004: Hai tiến trình ứng dụng (API và Builder worker)

Trạng thái: **CONFIRMED** · Ngày: 11/12/2026

## Bối cảnh

Bản thiết kế sơ bộ chia ba tiến trình: backend, AI Service, Builder. Cách chia đó hợp lý khi backend viết bằng Rust. Sau [ADR-0003](0003-backend-python-fastapi.md), cả ba đều là Python. Tải giai đoạn luận văn là 1–5 người dùng đồng thời; hệ thống chạy trên laptop 16 GB RAM.

## Quyết định

Hai tiến trình ứng dụng, chung một codebase Python, khác entrypoint:

1. **API**: một ứng dụng FastAPI gồm module backend (auth, hội thoại, quản trị, job dispatch) và module AI (LangGraph, retrieval, kiểm chứng, memory). Module backend gọi module AI qua interface Python trong tiến trình, không qua HTTP.
2. **Builder worker**: lấy job từ bảng job PostgreSQL, dựng Graph Release.

Ranh giới module giữ như [ARCHITECTURE §4](../ARCHITECTURE.md#4-thành-phần-và-trách-nhiệm): module backend không truy vấn Neo4j; module AI không ghi đồ thị và không đọc bảng tài khoản.

## Hệ quả

- Bỏ lớp chuyển tiếp SSE và Internal API giữa backend và AI Service; hủy luồng và xử lý lỗi đơn giản hơn; ít container hơn.
- Không cần ký `user_context`: module backend tạo nó từ phiên đăng nhập và truyền trong tiến trình.
- Mất cách ly mạng giữa phần mở ra Internet và phần có kết nối Neo4j, model server. Bù lại bằng kỷ luật module (kiểm tra import trong CI) và mẫu truy vấn Neo4j đã đăng ký trong giao dịch đọc.
- Không tách được role PostgreSQL giữa backend và AI trong cùng tiến trình; vẫn tách schema.
- Builder chạy tiến trình riêng nên job nặng (embedding hàng loạt) không làm chậm chat.
- Tách module AI thành dịch vụ riêng sau này khả thi vì interface đã rõ; cần ADR mới nếu làm.
