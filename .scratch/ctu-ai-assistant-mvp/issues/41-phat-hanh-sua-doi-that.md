# 41: Phát hành một văn bản sửa đổi từ tệp thật và tra lại bản cũ

Status: needs-info

Blocked by: 13, 32, 34, 35, 40

Giai đoạn: P5

User story: 41, 45, 72, 73, 74, 75, 76, 77, 78, 81, 82, 83, 84, 87, 91, 108, 110

**Mục tiêu.** Khép kín J4 bằng một lần sửa đổi có nguồn thật, từ tải lên và xác minh tới khi người dùng nhìn thấy điều khoản đúng theo ngày.

**Phạm vi.** Chờ kết quả bàn giao có cấu trúc của B-06 và hai mốc văn bản thật được phép theo B-12, K-18. Chỉ nghiệm thu tích hợp trong môi trường tách biệt. Không tự bổ sung phần thiếu, thay đổi dataset hoặc yêu cầu mở rộng toàn bộ dữ liệu.

**Chủ trì và giao diện.** `documents` và `legal` liên kết khai báo với bản bàn giao qua adapter thật. `releases` nhận báo cáo từ worker và điều khiển phát hành. `documents` tra cứu bản đã kích hoạt qua AI.

**Seam kiểm thử.** Seam 2 → seam 1. Đối chiếu job, staging, báo cáo, thực hiện J4 qua Web và tra cứu REST bằng tài khoản khác. Ghi bằng chứng theo từng mốc trong Comments.

## Tiêu chí nghiệm thu

- [ ] Chọn văn bản có sửa đổi, kiểm tệp gốc, metadata và khai báo tác động có nguồn, đích, ngày. Theo dõi được từ kết quả chuẩn bị đã bàn giao tới đúng bản dựng, không tự đặt định danh hay quy tắc đánh số lại.
- [ ] Trước kích hoạt, Web pháp chế hiện thay đổi chưa phát hành và diff. Người dùng vẫn thấy bản cũ. Sai hash hoặc kiểm tra toàn vẹn thất bại không làm đổi active.
- [ ] Xác minh nguồn và quan hệ, duyệt đúng vai trò rồi ADMIN kích hoạt. Chỉ khi bản đã phát hành khớp mới bỏ dấu chờ. Tra hai ngày trả đúng hai phiên bản cùng đoạn nguồn. Giữ lịch sử, audit và căn cứ cũ. Thiếu mẫu thật thì ghi phần chưa kiểm, không kết luận từ fixture.

## Comments
