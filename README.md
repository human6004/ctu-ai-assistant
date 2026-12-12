# CTU AI Assistant

Trợ lý AI hỏi đáp văn bản pháp luật, quy định, quy chế và quy trình nghiệp vụ dành cho cán bộ, giảng viên Trường Đại học Cần Thơ (CTU). Hệ thống được định hướng xây dựng trên **Agentic Knowledge Graph** kết hợp **mô hình ngôn ngữ lớn chạy cục bộ (local LLM)**. API model chỉ dùng để test luồng với bộ dữ liệu thử nghiệm riêng được phép gửi ra ngoài.

> Hệ thống chỉ hỗ trợ tra cứu và giải đáp. Hệ thống không thay thế thẩm quyền quyết định chính thức của phòng pháp chế hoặc của người có thẩm quyền.

## Trạng thái dự án

- Giai đoạn hiện tại: **nghiên cứu và đặc tả sơ bộ**. Chưa có source code.
- Toàn bộ tài liệu thiết kế trong `docs/` đang ở trạng thái **DRAFT**. Đây là **bản thiết kế sơ bộ do AI chủ động nghiên cứu và đề xuất**, làm nền tảng cho phân tích chi tiết; không phải thiết kế cuối cùng. Mọi thành phần có thể được thay đổi hoặc thiết kế lại khi tìm được phương án tốt hơn.
- Dataset văn bản đang được xây dựng riêng, nằm ngoài phạm vi repo này ở giai đoạn hiện tại (xem [SCOPE.md](docs/SCOPE.md#dataset-là-phụ-thuộc-bên-ngoài)).

## Quy ước trạng thái quyết định

Mọi yêu cầu, phương án và quyết định trong tài liệu được gắn một trong các nhãn:

| Nhãn | Ý nghĩa |
|---|---|
| `CONFIRMED` | Yêu cầu hoặc quyết định đã được tác giả luận văn xác nhận. |
| `PROPOSED` | Phương án được đề xuất, chưa phải quyết định chính thức. |
| `TBD` | Vấn đề chưa xác định, được theo dõi trong [OPEN_QUESTIONS.md](docs/OPEN_QUESTIONS.md). |
| `EXPERIMENTAL` | Giải pháp cần nghiên cứu và thực nghiệm trước khi quyết định. |
| `DEFERRED` | Hoãn sang một phiên riêng. Chưa chốt trong phiên thiết kế hệ thống hiện tại. |

Phương án `PROPOSED` chỉ trở thành quyết định khi được tác giả xác nhận. Quyết định kiến trúc quan trọng được ghi thành ADR trong `docs/adr/`.

Nội dung trích từ nguồn tham khảo được ghi nguồn. Các đoạn bắt đầu bằng **Nhận định:** là đánh giá của người viết tài liệu, không phải nội dung của nguồn.

## Phương pháp phát triển

Tác giả luận văn là người trực tiếp trả lời câu hỏi, xác nhận yêu cầu và quyết định thiết kế hệ thống.

1. **Thiết kế sơ bộ (giai đoạn hiện tại):** AI nghiên cứu và đề xuất bộ tài liệu trong `docs/`. Phương án chưa được tác giả xác nhận giữ nhãn `PROPOSED` hoặc `TBD`.
2. **Phân tích chi tiết theo từng chủ đề:** dùng Matt Pocock Skills, chủ yếu là phiên grill-me, lần lượt theo thứ tự ở [ROADMAP.md §1](docs/ROADMAP.md#1-thứ-tự-phân-tích-chi-tiết), đầu vào là [OPEN_QUESTIONS.md](docs/OPEN_QUESTIONS.md). Trong mỗi phiên:
   - Đọc tài liệu hiện có và tài liệu liên quan trước khi đặt câu hỏi; tự nghiên cứu các vấn đề kỹ thuật chưa rõ thay vì hỏi tác giả.
   - Hỏi **từng câu một**; mỗi câu nêu các phương án, ưu nhược điểm và lựa chọn đề xuất.
   - Phản biện quyết định của tác giả nếu phát hiện vấn đề; không hỏi lại nội dung đã `CONFIRMED`.
   - Sau mỗi quyết định được thống nhất: cập nhật tài liệu, xử lý ảnh hưởng tới các thành phần khác, đổi nhãn sang `CONFIRMED`, đánh dấu câu hỏi đã xử lý trong OPEN_QUESTIONS, ghi ADR nếu là quyết định kiến trúc quan trọng.
3. **Lập issue và triển khai:** chỉ bắt đầu sau khi các chủ đề liên quan đã được phân tích chi tiết; issue và spec lưu trong `.scratch/`.

## Bản đồ tài liệu

| Chủ đề | Tài liệu chính |
|---|---|
| Thuật ngữ miền nghiệp vụ | [GLOSSARY.md](GLOSSARY.md) |
| Tổng quan, mục tiêu, ý tưởng tham khảo | [docs/PROJECT_OVERVIEW.md](docs/PROJECT_OVERVIEW.md) |
| Phạm vi và ranh giới | [docs/SCOPE.md](docs/SCOPE.md) |
| Yêu cầu chức năng và phi chức năng | [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) |
| Vai trò, phân quyền, user journey, màn hình | [docs/FUNCTIONAL_DESIGN.md](docs/FUNCTIONAL_DESIGN.md) |
| Kiến trúc tổng thể | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| Cấu trúc codebase MVP, seam kiểm thử và bàn giao cho to-tickets | [docs/CODEBASE_DESIGN.md](docs/CODEBASE_DESIGN.md) |
| Nghiên cứu công nghệ | [docs/TECH_STACK.md](docs/TECH_STACK.md) |
| Cơ sở dữ liệu (PostgreSQL, File Storage) | [docs/DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md) |
| Knowledge Graph pháp lý theo thời gian | [docs/KNOWLEDGE_GRAPH.md](docs/KNOWLEDGE_GRAPH.md) |
| Knowledge Graph Builder và Graph Release | [docs/KG_BUILDER.md](docs/KG_BUILDER.md) |
| Luồng hỏi đáp AI (LangGraph, retrieval, kiểm chứng) | [docs/AI_PIPELINE.md](docs/AI_PIPELINE.md) |
| Phục vụ mô hình local | [docs/MODEL_SERVING.md](docs/MODEL_SERVING.md) |
| Bộ nhớ hội thoại | [docs/MEMORY.md](docs/MEMORY.md) |
| Ranh giới và hợp đồng API | [docs/API_DESIGN.md](docs/API_DESIGN.md) |
| Bảo mật | [docs/SECURITY.md](docs/SECURITY.md) |
| Hiệu năng | [docs/PERFORMANCE.md](docs/PERFORMANCE.md) |
| Phương pháp nghiên cứu và đánh giá | [docs/EVALUATION.md](docs/EVALUATION.md) |
| Triển khai và vận hành | [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) |
| Lộ trình | [docs/ROADMAP.md](docs/ROADMAP.md) |
| Câu hỏi mở | [docs/OPEN_QUESTIONS.md](docs/OPEN_QUESTIONS.md) |
| Danh mục nguồn tham khảo | [docs/REFERENCES.md](docs/REFERENCES.md) |

Quy ước làm việc cho agent: [AGENTS.md](AGENTS.md). Issue và spec: thư mục `.scratch/` theo [docs/agents/issue-tracker.md](docs/agents/issue-tracker.md). Quyết định kiến trúc đã xác nhận: `docs/adr/`.
