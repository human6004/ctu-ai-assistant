# 38: Tra lại ai đã thay đổi tài khoản và cấu hình

Status: ready-for-agent

Blocked by: 29

Giai đoạn: P5

User story: 58, 85, 89, 100, 103

**Mục tiêu.** ADMIN tìm một thao tác trên Web, xem kết quả theo người, thời điểm, đối tượng và mã yêu cầu mà không thấy nội dung riêng tư.

**Phạm vi.** NFR-SC-03, SECURITY §7. Tra cứu audit chỉ ghi thêm, phân trang theo cursor (PROPOSED). Quyền LEGAL_OFFICER đọc audit văn bản (story 85) còn PROPOSED, không mặc định cấp.

**Chủ trì và giao diện.** `admin` gọi API `operations` đọc nhật ký do `audit` ghi từ các thao tác. Ghi nhận cùng giao dịch khi thành công, ghi lỗi riêng nếu giao dịch hủy là phương án PROPOSED.

**Seam kiểm thử.** Seam 1. Đăng nhập, đổi mật khẩu, tạo và khóa tài khoản thành công hoặc thất bại, lọc và duyệt qua nhiều trang. Khi các luồng khác có mặt, kiểm thêm bằng 47.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 54 Audit Log |
| Backend/Domain Owner | 38 truy vấn qua operations. Mỗi lệnh tự ghi audit |
| Integration Owner | 38 nối bộ lọc, phân trang và chi tiết chỉ đọc |
| Acceptance Owner | 38 · S1, che dữ liệu, cấm sửa hoặc đọc trái quyền |
| Dữ liệu và điều kiện kiểm | **Thử** · sự kiện thành công và thất bại. 47 kiểm chéo. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [29](29-cap-va-quan-ly-tai-khoan.md).
- Ticket phụ thuộc trực tiếp gồm [47](47-kiem-tra-quyen-va-an-toan.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [54](54-ui-admin.md).

Chỉ nối lọc và chi tiết đã che vào 54. Từng lệnh tự ghi. Kiểm thiếu quyền và không có thao tác sửa xóa.

## Tiêu chí nghiệm thu

- [ ] Tìm lại đúng người, thời điểm, hành động, đối tượng, kết quả và `request_id`. Không ghi nhận thành công giả sau giao dịch lỗi. Có thể tra sự kiện cấu hình cùng chuẩn qua dữ liệu thử.
- [ ] Không có thao tác sửa/xóa thủ công nhật ký. Không cho USER hoặc LEGAL_OFFICER đọc audit quản trị. Từ chối cả khi gọi REST trực tiếp.
- [ ] Đối chiếu dữ liệu thử chứa email, điện thoại, CCCD, số tài khoản và secret. Không thấy giá trị nhạy cảm, nội dung chat hay memory trong nhật ký hoặc log kỹ thuật.

## Comments
