# Thiết kế bộ nhớ hội thoại

Trạng thái: **DRAFT** · Nhãn trạng thái theo [README](../README.md#quy-ước-trạng-thái-quyết-định).

## 1. Nguyên tắc

| Nguyên tắc | Trạng thái |
|---|---|
| Hệ thống có cả Short-term Memory và Long-term Memory | CONFIRMED |
| Short-term và Long-term Memory **tự động** hoạt động; không xác nhận từng lần ghi nhớ | CONFIRMED (12/12/2026, G-01/G-03) |
| Không dùng memory hoặc câu trả lời cũ thay thế căn cứ pháp lý | CONFIRMED |
| Không đưa dữ liệu cá nhân, memory, hội thoại vào Knowledge Graph dùng chung | CONFIRMED |
| Không tự động lưu mọi thông tin nhạy cảm của cán bộ | CONFIRMED |
| Quyền ADMIN không mặc định cho phép đọc hội thoại, memory hoặc dữ liệu cá nhân | CONFIRMED |
| Không có module Consent Management hay Memory Control riêng; quyền dữ liệu nằm trong cài đặt tài khoản | CONFIRMED (12/12/2026, G-01) |
| Memory chỉ giúp hiểu ngữ cảnh: tham chiếu, dữ kiện đã nêu, thông tin về người hỏi, sở thích trình bày | CONFIRMED hướng |
| Câu hỏi nối tiếp luôn truy xuất và kiểm chứng lại trên release hiện hành | CONFIRMED hướng |
| Memory lưu ở server, đồng bộ giữa web và mobile | CONFIRMED |

## 2. Các loại bộ nhớ

```mermaid
flowchart TB
    subgraph TURN["Trong một lượt"]
        WM["Working memory<br/>LangGraph State"]
    end
    subgraph ST["Short-term Memory (trong một hội thoại)"]
        CP["Checkpoint"]
        HIS["Lịch sử tin nhắn<br/>(người dùng thấy)"]
        SUM["Tóm tắt hội thoại"]
        UF["Dữ kiện người dùng đã nêu<br/>(user_facts)"]
    end
    subgraph LT["Long-term Memory (giữa các hội thoại)"]
        MEM["Mục ghi nhớ<br/>(tự động trích xuất)"]
        PROF["Hồ sơ tài khoản<br/>(đơn vị, chức danh)"]
    end
    KG[("Knowledge Graph<br/>dùng chung")]
    WM --> CP
    HIS --> SUM
    SUM --> WM
    UF --> WM
    MEM -->|"memory_context"| WM
    PROF -->|"gợi ý mặc định"| WM
    WM -.->|"không bao giờ ghi"| KG
```

| Loại | Tầng | Nội dung | Nơi lưu | Phạm vi | Thời hạn | Trạng thái |
|---|---|---|---|---|---|---|
| Working memory | — | State của lượt đang xử lý | Bộ nhớ tiến trình, checkpoint | Một lượt | Hết lượt | CONFIRMED hướng |
| Checkpoint | Short-term | Trạng thái graph để tiếp tục sau interrupt (hỏi lại), khôi phục khi lỗi | PostgreSQL (schema AI), mã hóa khi lưu | Một thread | Theo hội thoại (§10) | CONFIRMED hướng |
| Lịch sử tin nhắn | Short-term | Câu hỏi, câu trả lời, trích dẫn, trạng thái, `release_id` | PostgreSQL (Chat), nội dung mã hóa khi lưu | Một hội thoại | Người dùng xóa hoặc hết hạn (§10) | CONFIRMED hướng |
| Tóm tắt hội thoại | Short-term | Tóm tắt các lượt cũ khi lịch sử dài | Chat DB hoặc checkpoint | Một hội thoại | Như lịch sử | CONFIRMED hướng |
| `user_facts` | Short-term | Dữ kiện người dùng nêu trong hội thoại (đối tượng, thời điểm, đơn vị) | State, checkpoint | Một hội thoại | Như lịch sử | CONFIRMED hướng |
| Mục ghi nhớ | Long-term | Thông tin dùng lại giữa các hội thoại, tự động trích theo danh sách loại được phép | `PostgresStore` theo namespace tài khoản | Một tài khoản | Đến khi người dùng xóa hoặc hết hạn (§10) | CONFIRMED (G-03) |
| Hồ sơ tài khoản | Long-term | Đơn vị, chức danh | PostgreSQL (tài khoản) | Một tài khoản | Theo vòng đời tài khoản | CONFIRMED hướng |

Lịch sử do backend quản lý là bản người dùng thấy; checkpoint là dữ liệu nội bộ của agent. Hai bản liên kết qua `thread_id`, nhưng không thay thế nhau.

## 3. Checkpoint và thread

- Checkpointer: `AsyncPostgresSaver` của LangGraph ([docs](https://docs.langchain.com/oss/python/langgraph/persistence)).
- `thread_id` ánh xạ một-một với `conversation_id`; không chứa thông tin cá nhân.
- Checkpoint mã hóa khi lưu (khóa ứng dụng từ biến môi trường; dùng serializer mã hóa của LangGraph nếu cấu hình được, nếu không thì mã hóa trường nhạy cảm bằng thư viện `cryptography`).
- Khi người dùng xóa hội thoại, backend xóa lịch sử và xóa checkpoint của thread tương ứng trong cùng tiến trình API.
- Dọn dữ liệu hết hạn do job định kỳ ở backend (§10).

## 4. Đưa ngữ cảnh vào lượt mới

1. Lấy N lượt gần nhất và tóm tắt các lượt cũ hơn (N phụ thuộc context window của model profile).
2. Nạp `memory_context` từ Long-term Memory của tài khoản (luôn bật; không có công tắc ghi nhớ).
3. Dùng ngữ cảnh để viết lại câu hỏi thành câu độc lập và cập nhật `user_facts`.
4. Truy xuất và kiểm chứng lại **từ đầu** trên release hiện hành. Câu trả lời cũ chỉ giúp biết người dùng đang nói về văn bản nào.
5. Nếu câu trả lời cũ dựa trên release khác release hiện hành, câu trả lời mới có thể ghi chú khác biệt nếu phát hiện được.

Thông tin lấy từ memory (ví dụ "người hỏi là giảng viên") là **giả định**, được nêu trong câu trả lời và người dùng có thể sửa trong lượt hỏi; không được dùng như căn cứ pháp lý.

Mở lại hội thoại cũ: câu trả lời cũ hiển thị kèm `release_id` và thời điểm trả lời. Nếu release đã thay đổi, giao diện báo "Câu trả lời này dựa trên dữ liệu ngày …, có thể đã thay đổi".

## 5. Tóm tắt hội thoại

- Tóm tắt do LLM local thực hiện, khi lịch sử vượt ngưỡng token (theo model profile).
- Tóm tắt giữ: chủ đề, văn bản đã nhắc, dữ kiện người dùng đã nêu, câu hỏi còn mở.
- Tóm tắt **không** ghi kết luận pháp lý như sự thật đã xác lập; chỉ ghi "đã hỏi về X, đã trả lời dựa trên văn bản Y".
- Tóm tắt có thể sai. Vì bước 4 ở §4 luôn truy xuất lại, sai sót của tóm tắt chỉ ảnh hưởng việc hiểu câu hỏi, không ảnh hưởng căn cứ.

## 6. Long-term Memory

CONFIRMED (12/12/2026, G-03): **tự động trích xuất có giới hạn**, không hỏi xác nhận từng lần.

### 6.1. Cách hoạt động

1. Sau mỗi lượt hỏi đáp đã hoàn tất, module AI đề xuất các mục ứng viên bằng Local LLM + structured output.
2. Chỉ giữ mục thuộc **danh sách loại được phép** (§6.2); mục thuộc loại cấm hoặc không khớp schema bị bỏ.
3. Ghi vào `PostgresStore` theo namespace `user:{user_id}` ([LangGraph Stores](https://docs.langchain.com/oss/python/langgraph/stores)).
4. Mỗi mục có: khóa loại, giá trị, nguồn (`conversation_id` / `message_id`), thời điểm tạo hoặc cập nhật.
5. Mục trùng khóa thì cập nhật giá trị mới (last-write-wins).

Không có màn hình Memory Control riêng. Người dùng quản lý qua **Cài đặt tài khoản**: xem danh sách mục đang lưu, xóa từng mục hoặc xóa toàn bộ, xuất và xóa lịch sử hội thoại.

**Tích hợp Ticket 24.** Backend chỉ nối bộ nhớ vào luồng AI khi adapter khai báo `is_local=True`. Sau khi hoàn tất lượt, tác vụ nền xử lý các tin của chính người hỏi trong lượt đó. Khi nhiều lần trích xuất cùng khóa trả về lệch thứ tự, hệ thống so thời điểm tạo tin nguồn trên PostgreSQL. Khi tiếp tục lượt, hệ thống đọc lại danh sách hiện tại. API xem và xóa được mô tả trong [thiết kế API](API_DESIGN.md#bộ-nhớ-dài-hạn-ticket-24).

### 6.2. Phạm vi ghi nhớ (G-07)

| Được phép | Ví dụ |
|---|---|
| Vai trò / đối tượng công tác dùng làm giả định | giảng viên, viên chức, hợp đồng |
| Đơn vị (nếu người dùng nêu và khác hồ sơ) | đơn vị X |
| Sở thích trình bày | trả lời ngắn / kèm bước quy trình |
| Chủ đề hoặc văn bản đang theo dõi trong nhiều hội thoại | đang hỏi về định mức giờ giảng |

| Cấm ghi vào Long-term Memory | Ví dụ |
|---|---|
| Định danh cá nhân và liên hệ | CCCD, số điện thoại, email cá nhân, địa chỉ nhà |
| Tài chính cá nhân | số tài khoản, mức lương cụ thể của cá nhân |
| Sức khỏe, kỷ luật, khiếu nại | bệnh, hình thức kỷ luật |
| Mật khẩu, mã OTP, nội dung đăng nhập | |
| Nguyên văn kết luận pháp lý như sự thật đã xác lập | |

"Không tự động lưu mọi thông tin nhạy cảm" được thực hiện bằng danh sách trên + bộ lọc mẫu (§7), không bằng xác nhận thủ công từng lần.

## 7. Thông tin nhạy cảm và mã hóa

| Biện pháp | Cách làm | Trạng thái |
|---|---|---|
| Mã hóa khi lưu | Nội dung tin nhắn, giá trị memory và checkpoint mã hóa bằng khóa ứng dụng (`cryptography`); TLS khi truyền | CONFIRMED hướng (G-01) |
| Cách ly tài khoản | Mọi truy vấn hội thoại/memory lọc theo `user_id` của phiên; kiểm thử tự động chống đọc chéo | CONFIRMED |
| Che trong log và trace | Middleware log: không ghi nguyên văn câu hỏi/câu trả lời; nếu có trường văn bản thì che mẫu CCCD, điện thoại, email, số tài khoản bằng regex trước khi ghi | CONFIRMED hướng (G-01) |
| Vết run | Tự động thu chỉ số vận hành: độ trễ từng bước, lỗi, trạng thái câu trả lời và mã lý do, số lần gọi model và token, model id và phiên bản, `release_id`, cấu hình xử lý, chỉ số truy xuất. Không lưu nội dung hội thoại. Chi tiết: [PERFORMANCE §6](PERFORMANCE.md#6-đo-lường) | CONFIRMED (G-05) |
| Cloud API | Chỉ dùng bộ dữ liệu thử nghiệm riêng được phép gửi ra ngoài. Không gửi lịch sử hoặc memory của người dùng thật (ADR-0001) | CONFIRMED |
| Đánh giá và huấn luyện | Không dùng hội thoại phát sinh trên hệ thống và Memory cá nhân làm dữ liệu đánh giá hoặc huấn luyện model; không có quy trình xuất, ẩn danh hội thoại cho mục đích này | CONFIRMED (12/12/2026, G-05) |

Che bằng mẫu không bắt hết thông tin nhạy cảm dạng tự do. Biện pháp chính vẫn là giới hạn phạm vi LTM, cách ly tài khoản và không cho ADMIN đọc nội dung mặc định.

## 8. Quyền truy cập dữ liệu cá nhân

Không có module quản lý quyền riêng tư riêng. Các quyền cần thiết nằm trong **Cài đặt tài khoản** và API `/me/...`.

| Đối tượng | Quyền | Trạng thái |
|---|---|---|
| Chủ sở hữu | Xem, đổi tên, xóa, **xuất** lịch sử hội thoại; xem và xóa mục Long-term Memory; xóa toàn bộ memory | CONFIRMED (12/12/2026, G-01/G-06) |
| LEGAL_OFFICER | Không đọc hội thoại, memory; chỉ xem lượt người dùng đã chủ động gửi kèm phản hồi (§9) | CONFIRMED (C-05) |
| ADMIN | Không đọc nội dung hội thoại/memory mặc định; chỉ xem số liệu tổng hợp, log kỹ thuật đã che và, như LEGAL_OFFICER, lượt người dùng đã chủ động gửi kèm phản hồi (FR-AD-10, C-05) | CONFIRMED |
| Truy cập ngoại lệ | Không có trong phiên bản đầu | CONFIRMED hướng (G-04) |

Chi tiết phân quyền: [SECURITY.md §3](SECURITY.md#3-phân-quyền). Biện pháp dữ liệu cá nhân: [SECURITY.md §8](SECURITY.md#8-dữ-liệu-cá-nhân).

## 9. Phản hồi của người dùng

Phản hồi (đúng/sai, thiếu căn cứ, góp ý) gắn với `message_id`, `release_id` và danh sách trích dẫn. Khi người dùng báo sai, agent tự tìm lại căn cứ ([AI_PIPELINE §6.5](AI_PIPELINE.md#65-khi-người-dùng-báo-câu-trả-lời-sai), CONFIRMED). Phản hồi đồng thời vào hàng đợi rà soát, chỉ gồm lượt được phản hồi: câu hỏi gốc, câu hỏi đã viết lại độc lập, câu trả lời, căn cứ, `release_id`, ghi chú; không gồm các lượt khác. Khi người dùng gửi phản hồi, giao diện nêu rõ nội dung này sẽ được LEGAL_OFFICER hoặc ADMIN xem (CONFIRMED, C-05). Phản hồi không tự động sửa dữ liệu hoặc Knowledge Graph.

## 10. Thời hạn lưu trữ và dọn dữ liệu

**CONFIRMED (Ticket 04).** Bản băm khóa chống trùng gắn với hội thoại hoặc lượt hỏi và bị xóa cùng dữ liệu đó. Không lưu khóa gốc. Thời hạn này độc lập với bộ đệm SSE và khóa mã hóa phiên của 29.

CONFIRMED hướng (12/12/2026, G-02): thời hạn do backend quản lý qua cấu hình hệ thống; job định kỳ dọn. Giá trị mặc định (đổi được bằng cấu hình, không cần hỏi lại khi triển khai code):

| Loại dữ liệu | Mặc định | Khi hết hạn |
|---|---|---|
| Hội thoại, tin nhắn, tóm tắt, checkpoint | 180 ngày kể từ hoạt động cuối của hội thoại | Xóa cứng hội thoại và checkpoint. Bản lưu snapshot của release không còn hội thoại nào trỏ tới thì job dọn xóa theo (E-07) |
| Long-term Memory | 365 ngày kể từ lần cập nhật cuối; hoặc khi người dùng xóa / xóa tài khoản | Xóa mục |
| Vết run (không có nội dung hội thoại) | 90 ngày | Xóa |
| Audit log | 365 ngày | Xóa hoặc chuyển lưu trữ lạnh (TBD khi có hạ tầng) |
| Sự kiện SSE | Không lưu dài hạn. Chỉ lưu tạm trong vòng đời run và một khoảng ngắn sau khi run kết thúc, để client kết nối lại bằng `Last-Event-ID` (CONFIRMED, spec MVP; [API_DESIGN §4.2](API_DESIGN.md#42-vòng-đời-một-lượt-hỏi)) | Xóa. Mất kết nối không chạy lại run; kết quả đã hoàn thành lấy từ tin nhắn đã lưu |

Người dùng xóa hội thoại hoặc memory thì xóa ngay, không chờ hết hạn.

**Khôi phục (CONFIRMED, J-03).** Yêu cầu xóa vẫn có hiệu lực sau khi phục hồi bản sao cũ. Đề xuất dùng cùng thao tác xóa cho luồng trực tiếp và script `restore`, theo [DEPLOYMENT §4](DEPLOYMENT.md#4-sao-lưu-và-khôi-phục). Xóa hội thoại bao gồm tin nhắn, trích dẫn đã lưu, tóm tắt, checkpoint và nội dung lượt trong hàng đợi phản hồi. Xóa Long-term Memory áp dụng cho mục đã chọn hoặc toàn bộ mục của tài khoản tới mốc xóa. Hai phạm vi độc lập. Không dùng lại bản sao `memory_context` cũ trong checkpoint khi tiếp tục lượt, phải nạp lại các mục hiện còn.

**Áp dụng cho mục ghi nhớ (phương án PROPOSED của J-03).** Volume `deletions` lưu `/var/lib/ctu-deletions/memory.jsonl` ngoài dump PostgreSQL. Mỗi dòng chỉ có chủ, phạm vi, khóa nếu có và mốc xóa. Giữ nhật ký hiện hành khi phục hồi. Trước khi cho phép truy cập lại, gọi `ctu_assistant.ai.long_term.replay_deletions(dsn, message_key, journal)` trên cơ sở dữ liệu vừa phục hồi với khóa ứng dụng và đường dẫn nhật ký. Dừng phục hồi nếu thiếu hoặc không đọc được nhật ký. Có thể áp dụng lại cùng dấu nhiều lần. Mục được cập nhật sau mốc xóa vẫn còn. Ticket 24 chỉ cung cấp thao tác này cho Long-term Memory.
