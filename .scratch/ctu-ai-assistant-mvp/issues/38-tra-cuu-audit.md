# 38: Tra lại ai đã thay đổi tài khoản và cấu hình

Status: ready-for-agent

Blocked by: 29

Giai đoạn: P5

User story: 58, 85, 89, 100, 103

**Mục tiêu.** ADMIN tìm một thao tác trên Web, xem kết quả theo người, thời điểm, đối tượng và mã yêu cầu mà không thấy nội dung riêng tư.

**Phạm vi.** NFR-SC-03, SECURITY §7. Tra cứu audit chỉ ghi thêm, phân trang theo cursor (PROPOSED). Quyền LEGAL_OFFICER đọc audit văn bản (story 85) còn PROPOSED, không mặc định cấp.

**Chủ trì và giao diện.** `admin` gọi API `operations` đọc nhật ký do `audit` ghi từ các thao tác. Ghi nhận cùng giao dịch khi thành công, ghi lỗi riêng nếu giao dịch hủy là phương án PROPOSED.

**Seam kiểm thử.** Seam 1. Đăng nhập, đổi mật khẩu, tạo và khóa tài khoản thành công hoặc thất bại, lọc và duyệt qua nhiều trang. Khi các luồng khác có mặt, kiểm thêm bằng 47.

## Tiêu chí nghiệm thu

- [ ] Tìm lại đúng người, thời điểm, hành động, đối tượng, kết quả và `request_id`. Không ghi nhận thành công giả sau giao dịch lỗi. Có thể tra sự kiện cấu hình cùng chuẩn qua dữ liệu thử.
- [ ] Không có thao tác sửa/xóa thủ công nhật ký. Không cho USER hoặc LEGAL_OFFICER đọc audit quản trị. Từ chối cả khi gọi REST trực tiếp.
- [ ] Đối chiếu dữ liệu thử chứa email, điện thoại, CCCD, số tài khoản và secret. Không thấy giá trị nhạy cảm, nội dung chat hay memory trong nhật ký hoặc log kỹ thuật.

## Comments
