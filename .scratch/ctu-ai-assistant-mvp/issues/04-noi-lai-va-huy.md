# 04: Gửi lại, nối lại và dừng một lượt mà không chạy hai lần

Status: ready-for-agent

Blocked by: 02

Giai đoạn: P1

User story: 14, 32, 33, 34, 50, 58

**Mục tiêu.** Người dùng mất mạng vẫn theo dõi tiếp được. Chỉ lệnh dừng chủ động mới hủy suy luận đang chạy.

**Phạm vi.** API_DESIGN §4.2 và CODEBASE_DESIGN §4. Giữ sự kiện tạm trong run và một khoảng ngắn sau khi xong (TBD, cấu hình được). Cơ chế bộ đệm trong tiến trình và đối soát khi khởi động là PROPOSED.

**Chủ trì và giao diện.** `conversations` sở hữu tác vụ và ID sự kiện, `transport` nối lại bằng `Last-Event-ID`, `chat` có nút dừng gọi REST → `cancel_run`. Giữ phần ghi lịch sử độc lập với kết nối HTTP.

**Seam kiểm thử.** Seam 1. Hai client HTTP đọc SSE thật, dùng adapter giả biết chờ, đếm lần gọi, nhận hủy và trả kết quả muộn. Kiểm cả trường hợp đổi tài khoản.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 52 dừng và khôi phục, 55 thao tác chạm |
| Backend/Domain Owner | 04 chống trùng hai POST, đối soát, hàng đợi và vòng đời run |
| Integration Owner | 04 nối REST, SSE, dừng và [đối soát 201/202](../reviews/ticket-ownership-audit.md#doi-soat-04) |
| Acceptance Owner | 04 · S1 hai client, mất phản hồi, hủy, nối lại không chạy lặp |
| Dữ liệu và điều kiện kiểm | **Thử** · SSE thật, adapter chờ. 29 kiểm lại phần phiên. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [02](02-hoi-dap-dau-tien.md).
- Ticket phụ thuộc trực tiếp gồm [19](19-hoi-lam-ro-va-tiep-tuc.md), [49](49-truy-cap-thu-qua-https.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [52](52-ui-user.md), [55](55-ui-mobile.md).
- Phối hợp ngoài DAG với [29](29-cap-va-quan-ly-tai-khoan.md).

### Đối soát khi mất HTTP 201 hoặc 202

1. Giữ hai POST độc lập. Tạo khóa chống trùng riêng trước từng POST tạo hội thoại và gửi câu hỏi. Một hội thoại đã tạo có thể chưa có câu đầu.
2. Theo đúng chủ và thao tác, cùng khóa và cùng payload trả lại kết quả đã ghi nhận. Cùng khóa khác payload báo xung đột. Không tạo thêm hội thoại, tin nhắn, run hay lần suy luận.
3. Một GET đối soát chỉ đọc cho cả hai giao dịch. Xác thực, kiểm chủ rồi tra trạng thái yêu cầu và khôi phục `conversation_id` khi mất 201 hoặc `run_id` khi mất 202 nếu đã ghi nhận. Không tiết lộ giao dịch khác chủ, tạo dữ liệu hay gọi model. GET run hiện có chỉ dùng khi biết ID.
4. 52 hiển thị **chưa xác nhận** khi chưa rõ kết quả, cho đọc lại và không tự gửi lại. Không lộ khóa đối soát trong URL, log hay `history.state`. Khóa mã hóa của 29 có mục đích riêng.

Giữ SSE, nối lại, hủy, giới hạn đồng thời và mọi tiêu chí gốc. Kiểm hai client, mất phản hồi trước/sau khi ghi, F5, GET lỗi và hủy đua hoàn tất. Đếm riêng hai POST và lần gọi model, tách refresh. Kiểm lại với 52 sau khi có phiên của 29. Tên endpoint, schema, trạng thái trả về, cách truyền và thời hạn lưu khóa **TBD**.

## Tiêu chí nghiệm thu

- [ ] NFR-PF-02. Giới hạn số lượt suy luận đồng thời. Hàng đợi hữu hạn và giới hạn chờ là PROPOSED, giá trị cấu hình TBD. Đầy hoặc chờ quá hạn trả `UNAVAILABLE` kèm thông báo bận, khác `429` do rate limit. Hủy khi đang chờ không chạy model.

- [ ] Gửi đồng thời cùng tài khoản, hội thoại, khóa và nội dung nhận cùng run, một tin nhắn và một lần xử lý. Cùng khóa khác nội dung báo xung đột. Không chia sẻ khóa xuyên tài khoản.
- [ ] Mất mạng không hủy run. Nối lại lúc có sự kiện mới chỉ nhận ID lớn hơn mốc, không hụt hay nhân đôi. Mở thêm tab không làm tăng số lần gọi model.
- [ ] Khi đã xong, tải lại đọc tin nhắn, trạng thái và trích dẫn nếu có từ lịch sử, kể cả sau khi bộ đệm hết hạn. Không lưu SSE dài hạn. Khởi động lại báo gián đoạn với run mất tác vụ, không tự chạy lại.
- [ ] Hủy lặp an toàn, truyền hủy đến suy luận, nhả tài nguyên và lưu trạng thái thực thi. Khi hủy đua với hoàn tất chỉ một kết quả cuối thắng, chặn kết quả muộn. Không thêm trạng thái quyết định pháp lý. Người khác không hủy hoặc nối lại được.

## Comments
