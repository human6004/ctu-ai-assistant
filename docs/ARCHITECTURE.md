# Kiến trúc CTU AI Assistant

Web và Android dùng chung một API. Trong API, Backend quản lý quyền và hội thoại, còn AI tìm và kiểm căn cứ. Thiết kế tách một worker dựng đồ thị khỏi API. Hai tiến trình dùng chung mã Python và trao đổi công việc qua PostgreSQL.

## Bản đang chạy

[Compose mặc định](../deploy/compose.yaml) khởi động PostgreSQL, chạy `setup` một lần để [khởi tạo dữ liệu](../src/ctu_assistant/bootstrap.py), sau đó chạy API và Caddy. Caddy phục vụ bản React tĩnh và chuyển tiếp `/api/*`. APK đóng gói React bằng Capacitor và kết nối đến máy chủ HTTPS do người dùng chọn.

[API](../src/ctu_assistant/api.py) tạo LangGraph trong tiến trình FastAPI. `from_env` mặc định không có model hay embedding. Bản Compose này cũng chưa cấp đích đồ thị, kho nguồn hay worker. Một tiến trình API giữ hàng đợi hỏi đáp và bộ đệm sự kiện trong RAM. Vì vậy chỉ chạy một tiến trình API để yêu cầu nối lại hoặc hủy tìm được đúng lượt.

PostgreSQL đã lưu tài khoản, hội thoại, trạng thái lượt, checkpoint, nhật ký và thông tin bản phát hành. Kho biên tập nội dung đã duyệt vẫn cần xây dựng.

[Worker](../src/ctu_assistant/worker.py) đã có hàm nhận việc, dựng và xác minh. [Kiểm thử tích hợp](../tests/api/test_direct_citation.py) cung cấp bộ đọc snapshot, hai đích Neo4j và các mô hình giả. Chưa có dịch vụ tự chạy đầy đủ chuỗi này khi cài ứng dụng.

## Kiến trúc mục tiêu

```mermaid
flowchart TD
    Web["Web và Android"] -->|HTTPS| API["FastAPI và AI Agent"]
    API -->|Phiên, hội thoại, duyệt và phát hành| DB["PostgreSQL"]
    API -->|Nộp và đọc tệp| Files["Kho tệp gốc và bản trích"]
    API -->|Chỉ đọc bản đã ghim| Graph["Neo4j blue và green"]
    API -->|Hỏi đáp và tìm theo nghĩa| Models["Local LLM và embedding"]
    DB <-->|Công việc và kết quả| Worker["Worker xử lý tài liệu và KG Builder"]
    Worker -->|Đọc và lưu tệp| Files
    Worker -->|Chỉ ghi đích staging| Graph
    Worker -->|Tạo vector| Models
```

**PostgreSQL giữ nội dung đã duyệt và quyết định phát hành.** Kho tệp giữ nguyên bản gốc để đối chiếu. Neo4j phục vụ truy vấn trên một bản tri thức đã chốt, có thể dựng lại. Người biên tập sửa bản nháp có lịch sử, không sửa trực tiếp đồ thị đang dùng.

| Thành phần | Trách nhiệm và giới hạn |
| --- | --- |
| [React và TypeScript](../client/src/) | Dùng SDK sinh từ OpenAPI, nhận tiến trình qua Server-Sent Events (SSE), đọc lại bản lưu sau mất kết nối. Việc ẩn nút trên giao diện không cấp hoặc thu hồi quyền. |
| [Backend](../src/ctu_assistant/backend/) | Xác thực, kiểm quyền, chống gửi trùng, ghim bản tri thức, lưu kết quả và ghi nhật ký. Gọi AI qua [hợp đồng Python](../src/ctu_assistant/ai/public.py). Không tự truy vấn Neo4j. |
| [AI](../src/ctu_assistant/ai/) | Dùng ngữ cảnh Backend đã kiểm quyền, [truy vấn đọc](../src/ctu_assistant/graph/queries.py) và [giao diện model](../src/ctu_assistant/models.py). Không đọc bảng tài khoản, ghi đồ thị hoặc tự chọn máy chủ. |
| [KG Builder](../src/ctu_assistant/builder/) | Đọc đầu vào đã chốt, lập kế hoạch dựng, ghi đích rảnh và báo kết quả kiểm tra. Worker không phê duyệt hay kích hoạt bản dựng. |
| [Registry](../src/ctu_assistant/registry.py) | Quản lý công việc, khóa đích, bản đang phục vụ và các lượt còn sử dụng bản cũ trong PostgreSQL. |

## Một lượt hỏi đi qua hệ thống thế nào?

1. Sau khi xác thực và đồng ý xử lý dữ liệu, client tạo hội thoại rồi gửi câu hỏi. Mỗi thao tác dùng `Idempotency-Key` riêng. Backend kiểm chủ sở hữu, nhận lượt (`run_id`) và ghim `release_id` đang phục vụ nếu có.
2. AI xử lý câu hỏi trên bản đã ghim. [Backend](../src/ctu_assistant/backend/conversations.py) phát tiến trình, lưu câu hỏi làm rõ hoặc câu trả lời đã kiểm rồi mới phát nội dung qua [SSE](../src/ctu_assistant/backend/events.py). Lịch sử lấy từ PostgreSQL.
3. **Nối SSE** đọc tiếp sự kiện của lượt cũ. **Bổ sung dữ kiện** tiếp tục cùng lượt và bản đã ghim khi còn hạn. **Hỏi tiếp** tạo lượt mới, lấy bản đang phục vụ và kiểm lại căn cứ.
4. Khi API khởi động lại, lượt còn `running` chuyển thành `interrupted`. API khôi phục lượt đang chờ làm rõ còn hạn. Không tự chạy lại câu hỏi.

## Chuyển sang nguồn thật

Bắt đầu với một bản trích được phép phổ biến và đã đối chiếu thủ công. Nối worker, kho tệp, hai đích Neo4j và model nội bộ. Tắt chế độ xem trước, hỏi trên Web rồi mở cùng đoạn nguồn trước và sau khi tải lại trang. Khi LLM dừng, vẫn phải tra được nguyên văn nếu nguồn và các phép kiểm bắt buộc còn sẵn sàng.

Sau đó mở rộng [khâu nhập và duyệt](KNOWLEDGE_GRAPH.md) và [cách Agent chọn công cụ](AI_AGENT.md). Giữ khả năng đọc trích dẫn cũ, tiếp tục lượt chờ và quay lại bản an toàn khi thay đổi cấu trúc dữ liệu.
