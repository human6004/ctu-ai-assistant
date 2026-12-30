# Thiết kế chức năng, phân quyền và user journey

Trạng thái: **DRAFT** · Nhãn trạng thái theo [README](../README.md#quy-ước-trạng-thái-quyết-định). Danh mục yêu cầu: [REQUIREMENTS.md](REQUIREMENTS.md).

## 1. Chân dung người dùng

Do AI đề xuất dựa trên bối cảnh trường đại học công lập; tác giả đã xác nhận (CONFIRMED, C-13, 11/12/2026).

### USER — Cán bộ, giảng viên

- Dùng cả điện thoại và máy tính (CONFIRMED: web và mobile); thường hỏi giữa giờ dạy hoặc khi chuẩn bị hồ sơ, có thể tiếp tục hội thoại trên kênh còn lại.
- Không rành tên văn bản; hỏi theo tình huống: "Tôi đi hội thảo ở Hà Nội 3 ngày thì được thanh toán những khoản nào?".
- Quan tâm: căn cứ ở đâu, áp dụng cho mình không, cần nộp hồ sơ gì, nộp cho đơn vị nào, thời hạn bao lâu.
- Lo ngại: câu trả lời sai hoặc dùng văn bản cũ; dữ liệu cá nhân bị lưu ngoài ý muốn.

### LEGAL_OFFICER — Cán bộ pháp chế

- Làm việc chủ yếu trên web, xử lý nhiều văn bản, cần thao tác chính xác và có lịch sử.
- Tập trung vào nghiệp vụ quản lý, kiểm tra và cập nhật văn bản: văn bản nào sửa đổi văn bản nào, từ ngày nào; điều khoản nào hết hiệu lực; dữ liệu trên hệ thống có khớp bản gốc không.
- Cần xem được câu hỏi người dùng phản ánh sai để rà soát dữ liệu, nhưng không cần đọc toàn bộ hội thoại cá nhân.

### ADMIN — Quản trị viên

- Có đầy đủ chức năng của hệ thống, gồm chức năng nghiệp vụ pháp chế và chức năng quản trị (CONFIRMED).
- Quan tâm thêm: hệ thống chạy ổn định, tài nguyên GPU, tài khoản, sao lưu, phát hành và rollback đồ thị.

## 2. Phân quyền

Ba lớp quyền được tách riêng (PROPOSED về cách tổ chức):

| Lớp | Câu hỏi trả lời | Tài liệu |
|---|---|---|
| Quyền sử dụng chức năng | Vai trò nào được dùng màn hình, API nào | §2.1 |
| Quyền phê duyệt nghiệp vụ | Ai xác nhận nội dung pháp lý, ai cho phép phát hành release | §2.2 |
| Quyền truy cập dữ liệu cá nhân | Ai được đọc hội thoại, memory, dữ liệu cá nhân của người khác | §2.3, [MEMORY.md §8](MEMORY.md#8-quyền-truy-cập-dữ-liệu-cá-nhân) |

Có quyền chức năng không có nghĩa là có quyền phê duyệt, và không có nghĩa là được đọc dữ liệu cá nhân của người khác. Mọi người dùng đã đăng nhập xem được mọi văn bản đã phát hành; không phân quyền theo từng văn bản ([ADR-0002](adr/0002-khong-phan-quyen-van-ban.md)).

### 2.1. Quyền sử dụng chức năng

Ký hiệu: ✔ được phép · ◐ được phép có điều kiện · — không được phép · TBD chưa xác định.

| Chức năng | USER | LEGAL_OFFICER | ADMIN | Trạng thái |
|---|---|---|---|---|
| Hỏi đáp AI, hội thoại nhiều lượt (web và mobile) | ✔ | ✔ | ✔ | CONFIRMED |
| Lịch sử hội thoại (xem, đổi tên, xóa, xuất) và memory của chính mình (xem, xóa) | ✔ | ✔ | ✔ | CONFIRMED |
| Tra cứu, xem văn bản đã phát hành | ✔ | ✔ | ✔ | CONFIRMED |
| Gửi phản hồi câu trả lời | ✔ | ✔ | ✔ | CONFIRMED |
| Upload, cập nhật văn bản và metadata | — | ✔ | ✔ | CONFIRMED |
| Quản lý phiên bản, hiệu lực, quan hệ pháp lý | — | ✔ | ✔ | CONFIRMED |
| Kiểm tra dữ liệu pháp lý | — | ✔ | ✔ | CONFIRMED |
| Tóm tắt, thống kê văn bản | — | ✔ | ✔ | CONFIRMED |
| Xử lý phản hồi người dùng | — | ✔ | ✔ | CONFIRMED |
| Chạy Builder (dựng release staging) | — | ✔ | ✔ | CONFIRMED |
| Xác nhận nội dung release | — | ✔ | ✔ | CONFIRMED (§2.2) |
| Kích hoạt, rollback Graph Release | — | — | ✔ | CONFIRMED (§2.2) |
| Quản lý tài khoản, vai trò, đơn vị | — | — | ✔ | CONFIRMED |
| Cấu hình mô hình AI: local model (chạy chính) và API model (chỉ test luồng, [ADR-0001](adr/0001-hai-che-do-mo-hinh.md)) | — | — | ✔ | CONFIRMED |
| Giám sát hệ thống | — | — | ✔ | CONFIRMED |
| Sao lưu, khôi phục bằng script, không có màn hình quản lý (J-03) | — | — | ✔ | CONFIRMED |
| Xem audit log | — | ◐ log liên quan văn bản | ✔ | PROPOSED |

Nguyên tắc (CONFIRMED): `ADMIN` có đầy đủ chức năng, không bị hạn chế ở chức năng quản lý văn bản. `ADMIN` có **chế độ USER**: chuyển giao diện sang dạng người dùng thường (ẩn chức năng pháp chế và quản trị) và chuyển lại được; chế độ này chỉ đổi giao diện, không đổi quyền (CONFIRMED, C-03). `LEGAL_OFFICER` không có quyền quản trị hệ thống, quản lý tài khoản hoặc cấu hình AI.

### 2.2. Quyền phê duyệt nghiệp vụ

CONFIRMED (C-01, C-06, 11/12/2026). Release đi qua hai bước có người thực hiện, sau khi xác minh tự động đạt (`Verified`):

| Bước | Người thực hiện | Chuyển trạng thái |
|---|---|---|
| Xác nhận nội dung pháp lý | LEGAL_OFFICER hoặc ADMIN | `Verified` → `Approved` |
| Kích hoạt, rollback | ADMIN | `Approved` → `Active`; `Retired` → `Active` |

- Một người được làm cả hai bước, kể cả khi chính người đó đã cập nhật nội dung. Không bắt buộc hai người khác nhau ở giai đoạn luận văn.
- Mỗi bước ghi người và thời điểm thực hiện vào release descriptor và audit log.
- Four-eyes (bắt buộc người xác nhận khác người kích hoạt) thuộc giai đoạn triển khai tại trường ([SCOPE §5](SCOPE.md#5-giai-đoạn-dự-án-và-triển-khai)).

### 2.3. Quyền truy cập dữ liệu cá nhân

| Dữ liệu | USER | LEGAL_OFFICER | ADMIN | Trạng thái |
|---|---|---|---|---|
| Hội thoại, memory của chính mình | ✔ | ✔ | ✔ | CONFIRMED |
| Hội thoại, memory của người khác | — | ◐ chỉ lượt người dùng chủ động gửi kèm phản hồi (CONFIRMED, C-05) | ◐ như LEGAL_OFFICER: chỉ lượt được gửi kèm phản hồi; không có truy cập ngoại lệ trong phiên bản đầu (G-04) | CONFIRMED (C-05, G-04) |

Quyền chức năng đầy đủ của `ADMIN` không bao gồm quyền đọc dữ liệu cá nhân hoặc hội thoại của người dùng khi không có chính sách kiểm soát (CONFIRMED).

## 3. User journey

### J1. Cán bộ hỏi về chế độ nghỉ phép (đường trực tiếp + hỏi làm rõ)

```mermaid
sequenceDiagram
    actor U as Cán bộ (Mobile hoặc Web)
    participant BE as Backend
    participant AI as AI Service
    U->>BE: "Tôi được nghỉ phép năm bao nhiêu ngày?"
    BE->>AI: câu hỏi + ngữ cảnh người dùng được phép dùng
    AI-->>U: tiến trình: đang tìm căn cứ
    AI-->>U: CLARIFY: "Anh/Chị đã công tác tại trường bao nhiêu năm?"
    U->>BE: "12 năm"
    BE->>AI: tiếp tục từ trạng thái đã lưu
    AI-->>U: tiến trình: đang kiểm chứng
    AI-->>U: câu trả lời đã kiểm chứng + căn cứ + mốc hiệu lực đã xét
```

Điểm thiết kế: dữ kiện "12 năm" được giữ trong Short-term Memory của hội thoại. Nếu thuộc loại được phép, hệ thống có thể tự ghi vào Long-term Memory ([MEMORY.md §6](MEMORY.md#6-long-term-memory)).

### J2. Giảng viên hỏi câu nhiều vế (phân rã nhiệm vụ)

"Năm học này tôi dạy vượt giờ và có một bài báo ISI. Tôi được thanh toán vượt giờ thế nào và có được quy đổi giờ nghiên cứu không?"

1. Router xác định câu phức tạp, có hai vấn đề độc lập: thanh toán vượt giờ, quy đổi giờ nghiên cứu.
2. Câu hỏi được tách thành hai nhiệm vụ truy xuất chạy song song và một nhiệm vụ xét hiệu lực theo năm học.
3. Nếu phần quy đổi giờ phụ thuộc chức danh (giảng viên, giảng viên chính…), hệ thống hỏi làm rõ đúng dữ kiện đó.
4. Nếu đủ căn cứ cho vượt giờ nhưng thiếu căn cứ cho quy đổi, hệ thống trả lời một phần, nêu rõ phần còn thiếu và đơn vị nên liên hệ.

### J3. Người dùng xem căn cứ

Từ câu trả lời, người dùng chạm vào trích dẫn để xem nguyên văn điều khoản, tên văn bản, số hiệu, ngày ban hành, tình trạng hiệu lực tại mốc đã xét, các văn bản sửa đổi liên quan và liên kết đến tệp gốc nếu được phép.

### J4. Cập nhật văn bản sửa đổi

```mermaid
flowchart LR
    A["LEGAL_OFFICER hoặc ADMIN:<br/>upload văn bản mới<br/>(quyết định sửa đổi)"] --> B["Nhập/kiểm metadata:<br/>số hiệu, ngày ban hành, hiệu lực"]
    B --> C["Khai báo tác động:<br/>sửa đổi Điều X của văn bản Y<br/>từ ngày Z"]
    C --> D["Dữ liệu được chuẩn bị<br/>(pipeline dataset — TBD)"]
    D --> E["Builder dựng release staging"]
    E --> F["Kiểm tra: phiên bản mới,<br/>hiệu lực, quan hệ"]
    F --> G["Xác nhận nội dung (LEGAL_OFFICER/ADMIN)<br/>→ ADMIN kích hoạt release"]
```

Văn bản cũ không bị xóa; phiên bản cũ vẫn truy vấn được theo mốc thời gian. Bước D phụ thuộc dataset và là `TBD`.

### J5. Xử lý phản hồi sai

Người dùng đánh dấu câu trả lời sai → agent tự tìm lại căn cứ: trả lời lại nếu đủ căn cứ, nói trung thực là không đủ căn cứ nếu không tìm được, hướng dẫn liên hệ đơn vị liên quan ([AI_PIPELINE §6.5](AI_PIPELINE.md#65-khi-người-dùng-báo-câu-trả-lời-sai), CONFIRMED). Đồng thời (CONFIRMED, C-05), phản hồi vào hàng đợi rà soát; chỉ chứa lượt được phản hồi: câu hỏi gốc, câu hỏi đã viết lại độc lập, câu trả lời, căn cứ đã dùng, `release_id`, ghi chú của người dùng; không chứa các lượt khác của hội thoại. Người dùng được báo trước khi gửi rằng nội dung này sẽ được LEGAL_OFFICER hoặc ADMIN xem → LEGAL_OFFICER hoặc ADMIN phân loại: lỗi dữ liệu, lỗi truy xuất, lỗi diễn giải, ngoài phạm vi → nếu lỗi dữ liệu thì sửa và đưa vào release kế tiếp; nếu lỗi hệ thống thì chuyển cho quản trị hoặc nhóm phát triển.

### J6. Phát hành và rollback đồ thị

LEGAL_OFFICER hoặc ADMIN chạy Builder, xem báo cáo kiểm tra và xác nhận nội dung release. ADMIN kích hoạt release đã xác nhận (§2.2). Nếu phát hiện sự cố, ADMIN rollback về release trước đó. Chi tiết: [KG_BUILDER.md](KG_BUILDER.md).

### J7. Tiếp tục hội thoại trên kênh khác

Cán bộ bắt đầu hỏi trên điện thoại, sau đó mở website trên máy tính: danh sách hội thoại, nội dung đã trả lời và memory hiển thị như nhau vì cùng lưu ở server. Đồng bộ khi mở hoặc tải lại; lượt đang chạy hiển thị "đang xử lý", client xem tiếp tiến trình qua `GET /runs/{run_id}/events`. Không đẩy cập nhật tức thời giữa các thiết bị (CONFIRMED, C-12).

## 4. Phân loại chức năng (MoSCoW)

Trạng thái phân loại: CONFIRMED (C-08, 11/12/2026). Mỗi chức năng cốt lõi được tách thành **mức tối thiểu** (thuộc Must-have, đủ để đáp ứng yêu cầu) và **giải pháp nâng cao** (Should/Could hoặc EXPERIMENTAL), để không mở rộng MVP quá mức.

### 4.1. Chức năng cốt lõi: mức tối thiểu và nâng cao

| Chức năng (yêu cầu) | Must-have — mức tối thiểu | Nâng cao (không thuộc MVP) |
|---|---|---|
| Truy xuất và suy luận dựa trên Knowledge Graph (FR-QA-03, 04) | Exact, Vector, Full-text, RRF; traversal một bước theo allowlist; chọn phiên bản theo `as_of` | Reranker; traversal nhiều bước; tách từ tiếng Việt cho full-text |
| Hiệu lực và điều khoản chuyển tiếp (FR-QA-05) | Hiệu lực toàn bộ và từng phần theo `LegalEffect`; nhận diện và trích dẫn điều khoản chuyển tiếp liên quan, nêu rõ khi cần dữ kiện thời điểm | Tự động suy luận chuyển tiếp từ điều kiện được mã hóa có cấu trúc |
| Đối tượng, đơn vị, điều kiện áp dụng (FR-QA-06, 16) | Lọc và ưu tiên theo đơn vị, đối tượng đã gắn nhãn; phân biệt quy định chung và riêng; hỏi lại khi điều kiện trong căn cứ thiếu dữ kiện | `ApplicabilityCondition` có cấu trúc, đối chiếu tự động |
| Hướng dẫn quy trình nghiệp vụ (FR-QA-07) | Trả lời quy trình từ đoạn văn bản quy định quy trình, có trích dẫn; nêu đơn vị thực hiện nếu căn cứ có | Mô hình hóa đầy đủ `Procedure`/`ProcedureStep` cho nhiều quy trình |
| Kiểm chứng căn cứ pháp lý (FR-QA-08, 20) | Kiểm xác định: trích dẫn tồn tại, phiên bản đúng, số liệu và ngày khớp nguyên văn, điều kiện áp dụng; kiểm hỗ trợ ngữ nghĩa từng nhận định (Answer Verifier, F-05); chỉ hiển thị nội dung đã kiểm chứng | Evidence Judge; kiểm nhận định trước rồi diễn đạt (H3) |
| Hỏi đáp nhiều lượt (FR-QA-02) | Viết lại câu hỏi nối tiếp thành câu độc lập; giữ dữ kiện đã nêu; tóm tắt hội thoại dài | — |
| Câu hỏi nhiều vế (FR-QA-12) | Tách theo mẫu ý định thành nhiệm vụ có kiểu | Planner LLM với DAG, Specialist subgraph đầy đủ |
| Short-term Memory (FR-MM-01) | Checkpoint, lượt gần nhất, tóm tắt, dữ kiện đã nêu | — |
| Long-term Memory (FR-MM-02) | Tự động trích xuất theo danh sách loại được phép; người dùng xem/xóa trong Cài đặt tài khoản; đồng bộ web và mobile | — |
| Hỏi lại, không kết luận, hướng dẫn liên hệ (FR-QA-09, 10, 19) | Decision Policy xác định; đơn vị liên hệ theo căn cứ hoặc cấu hình mặc định | Evidence Judge làm tín hiệu phụ, chỉ đề xuất hạ quyết định |

### 4.2. Phân loại chung

| Mức | Chức năng |
|---|---|
| **Must-have** | Đăng nhập; hỏi đáp trên web và mobile, có hiển thị tiến trình; các chức năng cốt lõi ở mức tối thiểu (§4.1); trích dẫn và xem căn cứ; lịch sử hội thoại (xem, đổi tên, xóa, xuất); tra cứu văn bản; cách ly hội thoại và memory giữa tài khoản; Cài đặt tài khoản (xem/xóa memory); quản lý văn bản và metadata cơ bản; Builder và Graph Release (dựng, kiểm tra, kích hoạt, rollback); cấu hình mô hình (API model và local model); audit log; phản hồi câu trả lời và hàng đợi rà soát phản hồi; giám sát cơ bản (trạng thái dịch vụ, độ trễ, GPU); vết run và interface để tích hợp công cụ đánh giá offline sau. Công cụ đánh giá offline và benchmark: DEFERRED (spec MVP, nhóm I). |
| **Should-have** | Các giải pháp nâng cao ở §4.1 đã được thực nghiệm chứng minh có lợi. |
| **Could-have** | Tóm tắt văn bản; thống kê văn bản theo lĩnh vực và hiệu lực; trực quan hóa quan hệ văn bản; gợi ý câu hỏi tiếp theo; thông báo trong ứng dụng khi có release mới (số văn bản mới, được sửa đổi, lấy từ diff release — C-10). |
| **Won't-have (giai đoạn luận văn)** | Ra quyết định thay pháp chế; ghi vào hệ thống nghiệp vụ khác; văn bản mật; fine-tune toàn bộ văn bản; sinh viên và người ngoài trường; hỏi đáp bằng giọng nói; đa ngôn ngữ; push notification (phụ thuộc dịch vụ bên ngoài, C-10). Thuộc giai đoạn triển khai tại trường (CONFIRMED, [SCOPE §5](SCOPE.md#5-giai-đoạn-dự-án-và-triển-khai)): SSO, MFA, diễn tập khôi phục định kỳ, dashboard giám sát đầy đủ, SLA. Script sao lưu hằng ngày thuộc thiết kế hệ thống (J-03). |

FR-LO-06 (tóm tắt và thống kê văn bản) là yêu cầu CONFIRMED, mức ưu tiên Could-have (CONFIRMED).

### 4.3. Điều kiện giữ phạm vi Must-have

CONFIRMED (C-08, 11/12/2026), theo hạn chót tháng 3/2027 ([ROADMAP](ROADMAP.md)):

1. Mọi chức năng Must chỉ làm ở mức tối thiểu (§4.1). Không làm giải pháp nâng cao trước khi xong P6.
2. Giám sát chia hai mức: giám sát cơ bản là Must; giám sát đầy đủ thuộc giai đoạn triển khai tại trường.
3. App mobile dùng chung code với web: React + TypeScript, đóng gói mobile bằng Capacitor (CONFIRMED D-05, D-07).
4. Mốc kiểm tra khoảng **15/01/2027**: nếu chưa có luồng hỏi đáp đầu-cuối trên dữ liệu thật (P1–P2), hạ dần xuống Should theo thứ tự: câu hỏi nhiều vế (FR-QA-12) → xử lý riêng cho quy trình nghiệp vụ (FR-QA-07) → điều kiện áp dụng (FR-QA-06) → giao diện quản trị phụ (hàng đợi phản hồi, audit log, giám sát).

## 5. Màn hình dự kiến

Web và Mobile đều là kênh sử dụng chính thức (CONFIRMED, J-02). Một website hiển thị chức năng theo vai trò; hỏi đáp trên web và mobile tương đương nhau; tài khoản, lịch sử hội thoại và memory đồng bộ giữa hai kênh; quản lý văn bản và quản trị thực hiện trên web. Mobile là Android APK; địa chỉ Backend cấu hình được. Công nghệ: React + TypeScript, Capacitor ([TECH_STACK.md §6–7](TECH_STACK.md#6-web)).

### 5.1. Hỏi đáp và tra cứu trên Web và Mobile (mọi vai trò)

`USER` dùng được cả Web và Mobile (CONFIRMED). Các màn hình dưới đây có trên cả hai kênh; bố cục web tận dụng màn hình rộng, ví dụ hiển thị chi tiết căn cứ ở khung bên cạnh hội thoại (PROPOSED).

| Màn hình | Nội dung chính |
|---|---|
| Đăng nhập | Tài khoản được cấp; không có nút đăng ký (CONFIRMED, C-03) |
| Danh sách hội thoại | Tìm, đổi tên, xóa hội thoại |
| Hội thoại | Tin nhắn, tiến trình xử lý, câu trả lời đã kiểm chứng, thẻ trích dẫn, câu khuyến cáo từ template hệ thống (F-08), hướng dẫn liên hệ, nút phản hồi, nút dừng |
| Chi tiết căn cứ | Nguyên văn, văn bản, số hiệu, hiệu lực tại mốc đã xét, văn bản sửa đổi liên quan |
| Tra cứu văn bản | Tìm theo từ khóa, số hiệu, lĩnh vực; lọc theo hiệu lực |
| Tài khoản | Thông tin cá nhân; tự sửa đơn vị, chức danh (chỉ là gợi ý ngữ cảnh, không cấp quyền); đổi mật khẩu; xem/xóa mục Long-term Memory; xuất và xóa lịch sử hội thoại; đăng xuất. Không có màn hình Memory Control hay quyền riêng tư riêng |

### 5.2. Khu vực pháp chế và quản trị trên Web

| Màn hình | Vai trò | Nội dung chính |
|---|---|---|
| Tổng quan | LEGAL_OFFICER, ADMIN | Số văn bản, release đang hoạt động, phản hồi chờ xử lý, cảnh báo |
| Quản lý văn bản | LEGAL_OFFICER, ADMIN | Danh sách, bộ lọc, upload, metadata, tệp gốc |
| Chi tiết văn bản | LEGAL_OFFICER, ADMIN | Cấu trúc điều khoản, dòng thời gian phiên bản, tác động pháp lý vào và ra, điều khoản chuyển tiếp |
| Quan hệ pháp lý | LEGAL_OFFICER, ADMIN | Căn cứ, dẫn chiếu, sửa đổi; cảnh báo quan hệ chưa kiểm tra |
| Kiểm tra dữ liệu | LEGAL_OFFICER, ADMIN | Đối chiếu nguyên văn với tệp gốc, danh sách lỗi kiểm tra |
| Phản hồi người dùng | LEGAL_OFFICER, ADMIN | Hàng đợi rà soát, phân loại, ghi chú xử lý |
| Graph Release | LEGAL_OFFICER, ADMIN | Danh sách release, chạy Builder, báo cáo kiểm tra, xác nhận nội dung; kích hoạt và rollback (chỉ ADMIN) |
| Tác vụ | ADMIN | Tác vụ Builder và embedding; tiến độ và log. Sao lưu không có màn hình riêng |
| Người dùng và vai trò | ADMIN | Tạo tài khoản USER, LEGAL_OFFICER (email, mật khẩu ban đầu, vai trò, đơn vị, chức danh); đổi vai trò; khóa, mở tài khoản (CONFIRMED, C-03) |
| Cơ cấu tổ chức | ADMIN | Xem cây đơn vị theo thời điểm (từ release, chỉ đọc); sửa thông tin vận hành: tên hiển thị, liên hệ (lấy từ dataset, C-11); gán đơn vị liên hệ mặc định theo chủ đề bằng danh sách đơn vị và chủ đề sẵn có, không module riêng; tạo đề xuất thay đổi cơ cấu kèm căn cứ (đi qua xác minh và Graph Release); đơn vị chưa có căn cứ chỉ dùng cho tài khoản (B-08) |
| Cấu hình mô hình | ADMIN | Model profile theo vai trò (router, generator, embedding…), endpoint nội bộ, kiểm tra kết nối |
| Giám sát | ADMIN | Sức khỏe dịch vụ, độ trễ, GPU, hàng đợi |
| Audit log | ADMIN | Tra cứu nhật ký thao tác |
