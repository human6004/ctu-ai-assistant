# 28: Báo sai, tìm lại căn cứ và chỉ chia sẻ lượt được chọn

Status: ready-for-agent

Blocked by: 20, 21

Giai đoạn: P4

User story: 4, 5, 12, 13, 15, 40, 58, 67, 68, 69, 79, 103

**Mục tiêu.** Người dùng biết ai sẽ xem phản hồi, có thể kèm ghi chú và nhận kết quả kiểm tra lại khi báo sai. Bên rà soát chỉ thấy lượt đã gửi.

**Phạm vi.** J5, FR-US-06, FR-LO-08 và C-05 CONFIRMED. Gửi phản hồi, tìm lại và đọc hàng đợi qua API. 53 giữ giao diện phân loại, 37 nối nghiệp vụ xử lý ở P5. Mở rộng truy xuất và cách xử lý phản bác khi căn cứ giữ nguyên (story 40) vẫn PROPOSED.

**Chủ trì và giao diện.** `conversations` nhận phản hồi từ `chat` theo `message_id` đã kiểm quyền, liên kết `release_id` và Citation gốc. Khi báo sai, dùng `start_run` và SSE cho lượt tìm lại. Cung cấp danh sách rà soát giới hạn theo vai trò và thao tác xóa nội dung phản hồi theo hội thoại cho #25, kiểm chung ở #44.

**Seam kiểm thử.** Seam 1, REST + SSE. Dùng hội thoại fixture nhiều lượt, hai chủ sở hữu, ba vai trò và adapter giả với các kịch bản tìm được, thiếu căn cứ và lỗi nguồn.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 52 gửi, 55 chạm, 53 xem qua 37 |
| Backend/Domain Owner | 28 nhận, giới hạn một lượt và tìm lại |
| Integration Owner | 28 nối hộp thoại với API phản hồi và SSE khi báo sai |
| Acceptance Owner | 28 · S1, đúng chủ và lượt, hủy, nguồn lỗi. 37 kiểm xử lý |
| Dữ liệu và điều kiện kiểm | **Thử** · nhiều lượt, hai chủ, ba vai trò, không lộ memory. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [20](20-don-vi-phu-trach-va-lien-he.md), [21](21-kiem-chung-toan-bo-cau-tra-loi.md).
- Ticket phụ thuộc trực tiếp gồm [37](37-phan-loai-phan-hoi.md), [39](39-dong-bo-web-android.md), [44](44-don-du-lieu-het-han.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [52](52-ui-user.md), [53](53-ui-legal-officer.md), [55](55-ui-mobile.md).

52 xem trước và gửi qua 28. 28 kiểm chủ và ID tin đã lưu, tiếp nhận đúng một lượt, cung cấp bản chiếu đọc giới hạn và tìm lại khi báo sai. Theo C-05 và G-04 của OPEN_QUESTIONS, đối chiếu bản xem trước với dữ liệu 37 được đọc, kể cả câu viết lại. Không chép hội thoại hay Memory vào log. 37 xử lý trên hàng đợi duy nhất của 53.

## Tiêu chí nghiệm thu

- [ ] Trước khi gửi, giao diện nêu dữ liệu chia sẻ và người xem là LEGAL_OFFICER hoặc ADMIN. Người dùng chọn đúng, sai, thiếu căn cứ hoặc góp ý, kèm ghi chú nếu muốn. Hủy trước khi gửi không tạo bản ghi.
- [ ] Báo sai đưa lượt gốc vào hàng đợi và khởi tạo lượt tìm lại trên release hiện hành. Giữ trích dẫn cũ để đối chiếu. Kết quả mới qua Decision Policy, Legal Rules, kiểm trích dẫn và Answer Verifier trước khi hiển thị. Phản hồi không tự sửa dữ liệu hoặc đồ thị.
- [ ] Đủ căn cứ thì trả lời lại. Nếu vẫn thiếu sau vòng lặp, trả `PARTIAL` hoặc `ABSTAINED` kèm lý do và hướng dẫn liên hệ. Nguồn bắt buộc lỗi trả `UNAVAILABLE`, lượt được gửi vẫn còn trong hàng đợi.
- [ ] Chỉ LEGAL_OFFICER và ADMIN xem hàng đợi. Nội dung giới hạn ở câu hỏi gốc, câu hỏi viết lại, câu trả lời, căn cứ, `release_id` và ghi chú của đúng lượt được gửi. Không lộ lượt khác, memory, checkpoint hay đường đọc toàn hội thoại. Từ chối gửi thay chủ sở hữu.
- [ ] Dữ liệu lượt trong hàng đợi có thể xóa theo đúng hội thoại và chủ sở hữu mà vẫn giữ phản hồi của hội thoại khác. Khi tích hợp xóa, không còn đọc được lượt đã xóa trong hàng đợi.

## Comments
