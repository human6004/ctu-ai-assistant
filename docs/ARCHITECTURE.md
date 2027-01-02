# Kiến trúc CTU AI Assistant

Web và Android dùng chung một API. Trong API, Backend quản lý quyền và hội thoại, còn AI tìm và kiểm căn cứ. Thiết kế tách một worker dựng đồ thị khỏi API. Hai tiến trình dùng chung mã Python và trao đổi công việc qua PostgreSQL.

## Bản đang chạy

[Compose mặc định](../deploy/compose.yaml) khởi động PostgreSQL, chạy `setup` một lần để [khởi tạo dữ liệu](../src/ctu_assistant/bootstrap.py), sau đó chạy API và Caddy. Caddy phục vụ bản React tĩnh và chuyển tiếp `/api/*`. APK đóng gói React bằng Capacitor và kết nối đến máy chủ HTTPS do người dùng chọn.

[API](../src/ctu_assistant/api.py) tạo LangGraph trong tiến trình FastAPI. `from_env` mặc định không có model hay embedding. Bản Compose này cũng chưa cấp đích đồ thị, kho nguồn hay worker. Một tiến trình API giữ hàng đợi hỏi đáp và bộ đệm sự kiện trong RAM. Vì vậy chỉ chạy một tiến trình API để yêu cầu nối lại hoặc hủy tìm được đúng lượt.

PostgreSQL đã lưu tài khoản, hội thoại, trạng thái lượt, checkpoint, nhật ký và thông tin bản phát hành. Phản hồi tham chiếu lượt đã chốt và bản tri thức của lượt đó. API kiểm chủ sở hữu khi gửi và giới hạn loại phản hồi khi xử lý. Cấu hình model được mã hóa theo từng chức năng. Worker đọc qua view riêng, không có quyền đọc cấu hình chatbot. Bảng tài liệu, bản sửa, quyết định duyệt và liên kết snapshot lưu trong cùng PostgreSQL.

Với [cấu hình AI](../deploy/ai.yaml), hai đích Neo4j chạy đồng thời trên mạng nội bộ. [Worker](../src/ctu_assistant/worker.py) lấy việc từ PostgreSQL, dựng trên đích rảnh và xác minh. API kiểm đích qua Bolt, không cần Docker socket. Chỉ quản trị viên kích hoạt bản đã duyệt. API và worker cùng lưu tệp bất biến theo hash. API ghi từng yêu cầu nhập vào `app.imports`. Worker xử lý lại việc dở khi khởi động, tách bộ đọc tệp sang tiến trình giới hạn tài nguyên và tạo nháp. Khi phân tích lại, cùng worker nhận các khối Markdown của phiên bản đã lưu và bỏ qua bộ đọc. API mở ảnh vùng nguồn qua cùng bộ đọc. LLM nhập liệu dùng chung adapter với Agent, chỉ nhận các khối Markdown cùng trang và trả đề xuất theo schema. API kiểm quyền và lưu quyết định duyệt. Builder chỉ đọc snapshot đã duyệt.

## Kiến trúc khi chạy với AI

```mermaid
flowchart TD
    Web["Web và Android"] -->|HTTPS| API["FastAPI và AI Agent"]
    API -->|Phiên, hội thoại, duyệt và phát hành| DB["PostgreSQL"]
    API -->|Lưu bản gốc, bản trích và snapshot| Files["Kho bản trích và snapshot"]
    API -->|Chỉ đọc bản đã ghim| Graph["Neo4j blue và green"]
    API -->|Hỏi đáp và tìm theo nghĩa| Models["LLM đã chọn và embedding tự vận hành"]
    DB <-->|Công việc và kết quả| Worker["Worker xử lý tài liệu và KG Builder"]
    Worker -->|Đọc và lưu tệp| Files
    Worker -->|Chỉ ghi đích staging| Graph
    Worker -->|Đề xuất theo schema và tạo vector| Models
```

**PostgreSQL giữ hash snapshot, trạng thái và quyết định phát hành.** Kho tệp giữ bản trích bất biến để đối chiếu. Neo4j phục vụ truy vấn trên một bản tri thức đã chốt, có thể dựng lại. Nguồn lịch sử được đối chiếu qua bản phát hành của lượt hỏi, kể cả khi đích Neo4j đã dùng lại.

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

## Mở nguồn sau khi tải lại

Web đọc tối đa 100 hội thoại hoặc 200 tin nhắn mỗi trang qua REST, dùng `X-Next-Cursor` để đọc tiếp. Tìm kiếm giải mã tiêu đề theo lô phía máy chủ. Xuất toàn bộ vẫn bao gồm mọi trang. Các lượt đọc kho tri thức dùng token đã kiểm tra. Cookie làm mới vẫn được xoay trong khóa phiên. Khi chủ hội thoại chọn **Mở đoạn nguồn**, API đối chiếu `run_id` và `fragment_id` với trích dẫn đã lưu, kiểm hash tệp, trang, khoảng byte và nguyên văn. Giữ kho nguồn kể cả khi tái dùng đích Neo4j. Nếu không thể đối chiếu, Web báo lỗi. Tra nguyên văn theo định danh vẫn chạy khi model ngừng phục vụ nếu đủ căn cứ độc lập.
