# 03: Chạy lượt hỏi đầu tiên bằng model local nhỏ

Status: ready-for-agent

Blocked by: 02

Giai đoạn: P1

User story: 2, 3, 14, 35, 97, 113, 116, 117

**Mục tiêu.** Đổi cấu hình sang server local và nhận câu trả lời thật cho câu hỏi phi pháp lý trên cùng Web.

**Phạm vi.** ADR-0001, H-01/H-05, NFR-MT-01. Một adapter tương thích OpenAI cho vLLM trên Colab Pro qua tunnel tới model, cache trọng số trên Drive. Có thể chủ động chọn Ollama dự phòng. Không chốt model id (F-02 DEFERRED), engine production TBD. Không cần dataset.

**Chủ trì và giao diện.** `models` nhận profile, endpoint và assignment từ cấu hình, cung cấp `ChatModelPort` cho `runtime`. Chỉ adapter biết giao thức. Dùng Pydantic kiểm structured output, tách chỉ thị khỏi dữ liệu. Backend gọi `health` qua AI.

**Seam kiểm thử.** Seam 1. CI dùng adapter giả cho ca kết quả sai, timeout và lỗi. Kiểm bổ trợ riêng bằng local model nhỏ qua cùng REST + SSE và giao diện Web.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 52 chat, 54 cấu hình qua 31 |
| Backend/Domain Owner | 03 adapter model và kiểm tra kết nối |
| Integration Owner | 03 nối endpoint local vào luồng hỏi 02 |
| Acceptance Owner | 03 · S1 + Web, engine, phiên bản và số lần gọi thật |
| Dữ liệu và điều kiện kiểm | **Thử** · câu phi pháp lý và model local nhỏ thật. Ghi nguồn, checksum, giấy phép. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [02](02-hoi-dap-dau-tien.md).
- Ticket phụ thuộc trực tiếp gồm [14](14-nghiem-thu-p2-tren-tap-that.md), [31](31-cau-hinh-model.md), [48](48-thu-tai-khi-doi-release.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [52](52-ui-user.md), [54](54-ui-admin.md).

### Ghi chú nghiệm thu bổ sung · Story 117 trên Windows

**Acceptance Owner là Ticket 03.** Khi đủ thành phần, kiểm toàn hệ thống trong môi trường thử riêng theo [DEPLOYMENT §1.1](../../../docs/DEPLOYMENT.md#11-giai-đoạn-luận-văn-confirmed-11122026) và [CODEBASE_DESIGN §9](../../../docs/CODEBASE_DESIGN.md#9-vận-hành-và-ci). Chỉ LLM được chạy ngoài Docker Compose. Kiểm đổi endpoint LLM bằng cấu hình theo phiên Colab.

- Trên laptop Windows với Docker Desktop và WSL 2, dùng Docker Compose khởi động và kiểm tra từng dịch vụ ngoài LLM gồm reverse proxy, Web tĩnh, `api`, `kg-builder`, PostgreSQL, embedding CPU dùng chung và cả hai đích `neo4j-blue`, `neo4j-green`. Bật đích staging khi dựng, cho phép tắt đích rảnh theo ADR-0005.
- Qua reverse proxy, mở Web, đăng nhập, gửi câu hỏi, nhận kết quả qua REST/SSE và tải lại hội thoại. Xác nhận `api` lưu phiên và hội thoại trong PostgreSQL, module AI đọc Neo4j active.
- Theo dõi một job thử từ `api` qua PostgreSQL tới `kg-builder`. Kiểm worker ghi vào Neo4j staging và trả báo cáo qua registry. Xác nhận API và worker đều gọi được cùng dịch vụ embedding CPU.

Ghi vào `Comments` phiên bản Windows và Docker Compose, lệnh khởi động, trạng thái từng dịch vụ, log đã che thông tin nhạy cảm và kết quả từng luồng, kể cả lần đổi endpoint. Nếu chỉ kiểm model hoặc thiếu bằng chứng liên thông, ghi Story 117 **chưa nghiệm thu**.

## Tiêu chí nghiệm thu

- [ ] Với endpoint thật, hỏi về khả năng Trợ lý nhận được tiến trình rồi kết quả an toàn. Ghi bằng chứng riêng gồm provider, profile, engine, model id, phiên bản, số lần gọi và kết quả trong Comments. Adapter giả chưa đủ để đóng ticket.
- [ ] Đổi endpoint theo phiên bằng cấu hình. Giữ cấu hình đã chọn cho lượt đang chạy. Hỗ trợ sinh thường, streaming nội bộ và đầu ra có cấu trúc theo khả năng đã khai báo. Ghi nguồn trọng số chính thức, checksum và giấy phép.
- [ ] Đầu ra sai schema được thử lại hữu hạn trên cùng model rồi đi nhánh xác định an toàn hoặc trả `UNAVAILABLE`. Mất server thể hiện ở health và khi hỏi. Không chuyển sang Cloud API, không đưa khóa hay nội dung suy luận ra client.

## Comments
