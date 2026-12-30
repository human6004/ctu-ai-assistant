# Phạm vi hệ thống

Trạng thái: **DRAFT** · Nhãn trạng thái theo [README](../README.md#quy-ước-trạng-thái-quyết-định).

> Tài liệu này ghi nhận phạm vi đã được xác nhận và các điểm còn mở. Không tự mở rộng hoặc thu hẹp phạm vi khi chưa có xác nhận của tác giả.

## 1. Người dùng

| Nhóm | Vai trò hệ thống | Kênh sử dụng | Trạng thái |
|---|---|---|---|
| Cán bộ, giảng viên CTU | `USER` | Ứng dụng di động và website | CONFIRMED |
| Cán bộ phòng pháp chế | `LEGAL_OFFICER` | Website (hỏi đáp và quản lý văn bản) | CONFIRMED |
| Quản trị viên hệ thống | `ADMIN` | Website (đầy đủ chức năng: hỏi đáp, quản lý văn bản, quản trị) | CONFIRMED |
| Sinh viên, người ngoài trường | — | — | Ngoài phạm vi (PROPOSED, chưa được nêu trong yêu cầu) |

Web và Mobile đều là kênh sử dụng chính thức, cùng Backend API, AI Agent, tài khoản, lịch sử hội thoại và Memory; hỏi đáp tương đương (CONFIRMED, J-02, C-12). Mobile là Android APK cài trực tiếp; địa chỉ Backend cấu hình được. Quản lý văn bản và quản trị thực hiện trên web. `LEGAL_OFFICER` và `ADMIN` dùng mobile để hỏi đáp vì mobile dùng chung tài khoản.

## 2. Phạm vi nghiệp vụ

**CONFIRMED:** các vấn đề pháp lý, quy định và hoạt động có liên quan đến trường. Giảng dạy, tiền lương, nghiên cứu khoa học, thanh toán, nghỉ phép và thủ tục hành chính chỉ là ví dụ, **không phải danh sách giới hạn**.

**CONFIRMED:** ưu tiên các hoạt động thuộc **nhánh chính quyền** của trường.

**TBD:** các lĩnh vực Đảng, Công đoàn, Đoàn thể không bị loại trừ; có thể được bổ sung nếu khối lượng dữ liệu và độ phức tạp phù hợp quy mô luận văn ([OPEN_QUESTIONS.md C-07](OPEN_QUESTIONS.md#c-chức-năng-và-phân-quyền)).

### Phân tầng nguồn văn bản

Nhận định: các câu hỏi của cán bộ thường cần cả văn bản Nhà nước lẫn văn bản nội bộ. Ví dụ, chế độ nghỉ phép có căn cứ trong Bộ luật Lao động, luật về viên chức và quy định nội bộ của trường. Phạm vi nguồn văn bản đề xuất được chia tầng như sau; mức bao phủ cụ thể phụ thuộc dataset và là `TBD`.

| Tầng | Ví dụ loại văn bản | Vai trò trong hệ thống |
|---|---|---|
| T1. VBQPPL của Nhà nước | Luật, Nghị định, Thông tư liên quan giáo dục đại học, viên chức, lao động, tài chính, khoa học công nghệ | Căn cứ pháp lý cấp trên |
| T2. Văn bản của cơ quan chủ quản | Văn bản của Bộ Giáo dục và Đào tạo áp dụng cho cơ sở giáo dục đại học | Căn cứ và hướng dẫn |
| T3. Văn bản chung của CTU | Quy chế tổ chức và hoạt động, quy chế chi tiêu nội bộ, quy định về giờ chuẩn, quy trình | Nguồn chính cho câu hỏi nghiệp vụ |
| T4. Văn bản riêng của đơn vị thuộc CTU | Quy định, hướng dẫn của khoa, viện, phòng | Quy định riêng; phải phân biệt với quy định chung |

## 3. Chức năng trong phạm vi

Danh sách đầy đủ và phân loại MoSCoW nằm ở [FUNCTIONAL_DESIGN.md](FUNCTIONAL_DESIGN.md#4-phân-loại-chức-năng-moscow). Phạm vi cấp cao:

- Hỏi đáp nhiều lượt trên web và mobile, có trích dẫn, xét hiệu lực và phạm vi áp dụng; chỉ hiển thị nội dung đã kiểm chứng.
- Hỏi lại khi thiếu dữ kiện; không kết luận khi thiếu căn cứ; hướng dẫn liên hệ đơn vị có thẩm quyền.
- Hướng dẫn quy trình nghiệp vụ có căn cứ; cơ cấu tổ chức, chức năng nhiệm vụ của đơn vị.
- Quản lý văn bản, metadata, phiên bản, hiệu lực và quan hệ pháp lý.
- Xây dựng, xác minh và phát hành Knowledge Graph.
- Quản lý tài khoản, vai trò, đơn vị, cấu hình mô hình (API model và local model).
- Short-term Memory và Long-term Memory tự động; người dùng xem/xuất/xóa dữ liệu của mình trong Cài đặt tài khoản.
- Đánh giá và giám sát.

## 4. Ngoài phạm vi

| Nội dung | Lý do | Trạng thái |
|---|---|---|
| Ra quyết định pháp lý thay phòng pháp chế | Hệ thống chỉ hỗ trợ tra cứu | CONFIRMED |
| API model (cloud) để chạy chính; tự động fallback sang cloud | API model chỉ để test luồng với bộ dữ liệu thử nghiệm riêng được phép gửi ra ngoài ([ADR-0001](adr/0001-hai-che-do-mo-hinh.md)) | CONFIRMED |
| Jev Decision Layer | Đã loại khỏi thiết kế | CONFIRMED |
| Thiết kế, thu thập, OCR, parsing, chuẩn hóa dataset trong giai đoạn này | Dataset được phát triển riêng | CONFIRMED |
| Tạo benchmark dataset hoặc số liệu thực nghiệm ở giai đoạn này | Chỉ nghiên cứu phương pháp | CONFIRMED |
| Phân quyền xem theo từng văn bản; tài liệu bị hạn chế hoặc chưa xác định quyền sử dụng | Chỉ đưa vào tài liệu được phép phổ biến cho toàn bộ người dùng, kể cả tài liệu nội bộ ([ADR-0002](adr/0002-khong-phan-quyen-van-ban.md)) | CONFIRMED |
| Văn bản mật, văn bản chứa bí mật nhà nước | Rủi ro bảo mật vượt quy mô luận văn | PROPOSED |
| Hồ sơ cá nhân của cán bộ (lương thực nhận, hồ sơ nhân sự, đánh giá cá nhân) làm nguồn trả lời | Dữ liệu cá nhân, không phải tri thức pháp lý | PROPOSED |
| Tích hợp ghi vào hệ thống nghiệp vụ khác của trường (nộp hồ sơ, phê duyệt) | Hệ thống chỉ đọc và tư vấn | PROPOSED |
| Fine-tune mô hình bằng toàn bộ văn bản pháp luật | Tri thức lấy từ đồ thị; xem [MODEL_SERVING.md](MODEL_SERVING.md#7-kag-rag-fine-tuning-và-lora) | PROPOSED |
| SSO, MFA, giám sát đầy đủ, cam kết vận hành (SLA), four-eyes khi phát hành release | Thuộc giai đoạn triển khai tại trường (§5). Sao lưu hằng ngày là script của hệ thống (J-03) | CONFIRMED |

## 5. Giai đoạn dự án và triển khai

**CONFIRMED (A-02, 11/12/2026):**

- Luận văn xây dựng **nguyên mẫu chatbot**, phát triển và chạy thử như một chatbot thông thường.
- Triển khai cho trường là **giai đoạn sau luận văn**. Việc này chỉ thực hiện khi hệ thống đã chạy ổn định.
- Các hạng mục vận hành ở mức trường (SSO, MFA, diễn tập khôi phục định kỳ, giám sát đầy đủ, SLA) chưa làm ở giai đoạn luận văn. Script sao lưu hằng ngày thuộc thiết kế hệ thống (J-03).
- Chưa có đơn vị sử dụng hoặc bảo trợ cụ thể; người dùng là cán bộ CTU nói chung. Đơn vị bảo trợ và người vận hành (J-01) xét ở giai đoạn triển khai tại trường (A-03).

Các ràng buộc gắn với hạ tầng trường (G5, NFR-OP-02) là đích của giai đoạn triển khai tại trường, không phải điều kiện hoàn thành nguyên mẫu.

Các nguyên tắc vẫn áp dụng ngay cho nguyên mẫu vì khó bổ sung sau mà không đổi kiến trúc (PROPOSED): dữ liệu cá nhân không vào Knowledge Graph; cách ly hội thoại và memory giữa tài khoản; audit log; Graph Release bất biến và rollback.

## Dataset là phụ thuộc bên ngoài

**CONFIRMED.** Dataset văn bản đang được tác giả thiết kế và xây dựng riêng. Trong giai đoạn hiện tại, tài liệu thiết kế:

- Không thiết kế lại dataset, không thu thập, không OCR, không parsing, không chuẩn hóa dữ liệu.
- Không đưa dữ liệu giả vào dataset chính thức hoặc Graph Release phục vụ người dùng. Không tạo `DATASET.md`, không chỉnh sửa file dataset hiện có.
- **Fixture giả lập (CONFIRMED, 12/12/2026).** Được dùng trong toàn bộ kiểm thử đầu-cuối ở môi trường test cô lập, gồm snapshot thử, Builder, Knowledge Graph, Graph Release thử nghiệm, Retrieval, Planner, Decision Policy và Answer Verifier. Chỉ kích hoạt release thử trong môi trường đó. Không chuyển sang dataset chính thức, môi trường phục vụ người dùng hay bản sao lưu của môi trường đó. Fixture chứng minh hành vi kỹ thuật. Việc xác minh nội dung và schema trên tập thử thật được phép vẫn theo B-12. Nếu dùng Cloud API, bộ thử riêng còn phải được phép gửi ra ngoài theo [ADR-0001](adr/0001-hai-che-do-mo-hinh.md).
- Không tự quyết định định dạng, schema hoặc cấu trúc dataset cuối cùng.

Hệ thống chỉ định nghĩa **hợp đồng tiếp nhận ở mức khái niệm** (Builder cần những thông tin gì) trong [KG_BUILDER.md](KG_BUILDER.md#3-hợp-đồng-tiếp-nhận-dữ-liệu-mức-khái-niệm). Mọi quyết định phụ thuộc dataset thực tế được đánh dấu `TBD` và tổng hợp ở [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md#b-dataset-và-tiếp-nhận-dữ-liệu).
