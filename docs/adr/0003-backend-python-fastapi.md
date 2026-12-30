# ADR-0003: Backend nghiệp vụ dùng Python/FastAPI

Trạng thái: **CONFIRMED** · Ngày: 11/12/2026

## Bối cảnh

Bản thiết kế sơ bộ đề xuất Rust/Axum cho Application Backend (auth, hội thoại, cổng streaming) và Python cho AI Service, KG Builder. Lý do chính của Rust là chịu nhiều kết nối SSE dài.

Các quyết định đã chốt làm mất lý do đó:

- Giai đoạn luận văn chỉ phục vụ 1–5 người dùng đồng thời (H-02).
- Thời gian còn khoảng 12–16 tuần, tác giả làm một mình (A-04).
- AI Service bắt buộc dùng Python vì LangGraph; driver Neo4j cho Rust (`neo4rs`) còn ở giai đoạn phát triển.

## Quyết định

Application Backend viết bằng **Python/FastAPI**, cùng ngôn ngữ với AI Service và KG Builder. Ranh giới module giữ nguyên như [ARCHITECTURE](../ARCHITECTURE.md): backend không chứa logic AI, không truy vấn Neo4j; hợp đồng API với client không đổi.

## Hệ quả

- Một ngôn ngữ, một bộ công cụ (`pytest`, `ruff`, `mypy`), dùng chung Pydantic model và OpenAPI sinh từ FastAPI.
- Mất điểm nhấn kỹ thuật Rust trong luận văn.
- Viết lại backend bằng Rust ở giai đoạn triển khai tại trường vẫn khả thi nhờ hợp đồng API giữ nguyên; cần ADR mới nếu làm.
- Số tiến trình: xem [ADR-0004](0004-hai-tien-trinh-ung-dung.md).
