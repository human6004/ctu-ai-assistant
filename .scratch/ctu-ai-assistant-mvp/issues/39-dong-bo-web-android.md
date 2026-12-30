# 39: Tiếp tục cùng hội thoại và memory giữa Android và Web

Status: ready-for-agent

Blocked by: 25, 28, 29, 30, 32

Giai đoạn: P5

User story: 3, 10, 29, 32, 33, 41, 44, 46, 47, 48, 49, 50, 54, 55, 62, 67, 70, 87, 90

**Mục tiêu.** Bắt đầu hỏi trên điện thoại, mở Web theo dõi tiếp cùng lượt rồi quay lại điện thoại để xem kết quả, căn cứ và dữ liệu cá nhân đã đổi.

**Phạm vi.** J7, C-12, FR-US-07/08. Kiểm hai chiều dựa trên trạng thái server khi mở hoặc tải lại. Không đồng bộ đẩy, push notification hay bộ nhớ cục bộ riêng. Không buộc công cụ tự động hóa UI.

**Chủ trì và giao diện.** `app`, `transport`, `chat`, `account` và `documents` dùng cùng Public API, client sinh và ID run. `conversations` trả trạng thái, SSE và kết quả lưu cho chủ sở hữu.

**Seam kiểm thử.** Seam 1. Hai client đăng nhập độc lập với cùng tài khoản, một phiên tài khoản khác, fixture trên DB thật và adapter giả có đếm lần gọi. Bổ trợ bằng APK và Web.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 51 khung, 52 chức năng, 55 chạm |
| Backend/Domain Owner | 02 run, 04 nối lại, 19 làm rõ, 22–25 dữ liệu, 28 phản hồi, 29 phiên, 32 tra cứu |
| Integration Owner | 39 nối J7 hai chiều Web và APK qua cùng API |
| Acceptance Owner | 39 · S1 + Web và APK, một run, đọc lại thay đổi, đổi người |
| Dữ liệu và điều kiện kiểm | **Thử** · hai client, cùng chủ và khác chủ, DB thật. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [25](25-xoa-hoi-thoai-va-checkpoint.md), [28](28-phan-hoi-va-tim-lai-can-cu.md), [29](29-cap-va-quan-ly-tai-khoan.md), [30](30-hoi-dap-tren-apk.md), [32](32-tra-cuu-va-mo-nguon.md).
- Ticket phụ thuộc trực tiếp gồm [47](47-kiem-tra-quyen-va-an-toan.md), [50](50-doi-chieu-nghiep-vu-tren-tap-that.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [51](51-khung-ung-dung-va-dieu-huong.md), [52](52-ui-user.md), [55](55-ui-mobile.md).

Hai phiên độc lập cùng tài khoản, thêm tài khoản đối chứng. Kiểm cả hai chiều, một run, tiếp tục, hủy, xuất và xóa.

## Tiêu chí nghiệm thu

- [ ] Hỏi trên APK rồi mở Web, thấy đúng danh sách, tiêu đề và trạng thái đang xử lý. Theo dõi cùng run, trả lời làm rõ hoặc dừng trên kênh kia, không tạo lượt trùng. Kết quả đã xong lấy từ lịch sử.
- [ ] Từ Web thay hồ sơ, cách xưng hô, đổi tên hội thoại và xóa mục memory. Mở lại Android phản ánh đúng thay đổi. Thử chiều ngược lại, tìm và xuất lịch sử của mình rồi xóa hội thoại trên APK. Tải lại Web không còn hội thoại đó.
- [ ] Trên hai kênh hỏi, xem trích dẫn, tra văn bản, gửi phản hồi có thông báo trước. Thử đủ ba vai trò, quyền cá nhân giống nhau. Không thấy tính năng pháp chế và quản trị trên Android. Thoát rồi chuyển tài khoản không lộ dữ liệu cũ.

## Comments
