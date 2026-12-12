# 52: Giao diện USER

Status: ready-for-agent

Blocked by: 51

Giai đoạn: UI First · [Quy ước UI-only](../README.md#ui-only)

User story: 2–5, 29, 32, 41–46, 48, 51, 54, 55, 58, 62, 63, 67–70

## Mục tiêu

Người dùng hỏi đáp, mở lại hội thoại, tra cứu văn bản, xem căn cứ và quản lý thông tin cá nhân trong khung [51](51-khung-ung-dung-va-dieu-huong.md).

## Phạm vi

Theo [FUNCTIONAL_DESIGN §5.1, J3 và J5](../../../docs/FUNCTIONAL_DESIGN.md), dùng chung cho cả ba vai trò. Giữ [Chat](../../../client/src/chat/Chat.tsx), [Account](../../../client/src/account/Account.tsx) và `transport` của 01–02. Chỉ dùng fixture riêng cho phần chưa có API. Không gắn trích dẫn mẫu vào câu trả lời thật.

## Thành phần giao diện

- Danh sách hội thoại, tìm trong lịch sử, nội dung chat, tiến trình, ô nhập, thẻ trích dẫn và mẫu phản hồi. Nút dừng chỉ xuất hiện ở trạng thái vô hiệu hóa trên bản mẫu cho tới ticket 04.
- Bộ lọc, danh sách kết quả, chi tiết văn bản và căn cứ. Khung bên cạnh chat vẫn là PROPOSED (story 43).
- Hồ sơ và Cài đặt tài khoản gồm đổi mật khẩu, đăng xuất, thông tin công tác, cách xưng hô, lịch sử và bộ nhớ dài hạn.

## Tiêu chí nghiệm thu

- [ ] Dùng luồng [02](02-hoi-dap-dau-tien.md) gửi “Trợ lý làm được gì?”, xem tiến trình, đọc câu trả lời, chuyển hội thoại rồi tải lại đúng bản lưu. Khi mất SSE, tải lại lịch sử không gửi lại câu hỏi. Khi nguồn chưa sẵn sàng, giữ cảnh báo và không hiện căn cứ mẫu.
- [ ] Lọc cục bộ theo tiêu đề và mở đúng hội thoại của mình trong danh sách đã tải. Trên bản mẫu, xem được lựa chọn đổi tên, xuất, xóa và nội dung chia sẻ khi báo sai. Thông báo nêu rõ chỉ lượt được chọn sẽ tới LEGAL_OFFICER hoặc ADMIN. Không báo đã gửi, dừng, xuất hay xóa khi chưa có API.
- [ ] Lọc văn bản mẫu đã phát hành theo từ khóa, số hiệu, lĩnh vực, hiệu lực và ngày xét. Mở kết quả rồi quay lại giữ bộ lọc. Không tạo lượt chat hoặc lộ văn bản đang rà soát.
- [ ] Từ kết quả và trích dẫn mẫu, mở đúng điều khoản, phiên bản, nguyên văn, tên, số hiệu, cơ quan, ngày ban hành, hiệu lực tại ngày xét và văn bản sửa đổi. Đổi ngày tra cứu không đổi trích dẫn cũ. Thiếu tệp gốc thì nêu rõ, không tạo liên kết hỏng.
- [ ] Hồ sơ hiện đúng tài khoản, đổi mật khẩu và đăng xuất vẫn theo 01. Đơn vị, chức danh và cách xưng hô mẫu có ghi chú chưa thể lưu. Xem danh sách và lựa chọn xóa bộ nhớ mẫu trong Cài đặt. Không có bộ chọn vai trò hay công tắc ghi nhớ.
- [ ] Phân biệt đang tải, chưa có lịch sử, không có kết quả và lỗi tải. Có cách quay lại, bỏ lọc hoặc thử lại phù hợp. Lỗi nguồn không được diễn giải thành không có quy định.

## Seam kiểm thử

Trên trình duyệt, hồi quy REST/SSE của 01–02 tại Seam 1 với [các ca chat hiện có](../../../client/tests/chat.spec.ts). Kiểm riêng bản xem trước với hai phiên bản điều khoản, một nguồn thiếu, danh sách rỗng và lỗi tải. Kiểm tra mạng để bảo đảm thao tác mẫu không gọi API chưa có hoặc ghi vào lịch sử thật.

## Ngoài phạm vi

Không viết lại chat, thêm Backend, tự nối lại hay hủy lượt (04). Trích dẫn và tìm kiếm thật thuộc 11, 32. Quản lý lịch sử, bộ nhớ, phản hồi và lưu hồ sơ mới thuộc 22, 24, 25, 28, 29. Tối ưu riêng cho Mobile thuộc 55.

## Comments
