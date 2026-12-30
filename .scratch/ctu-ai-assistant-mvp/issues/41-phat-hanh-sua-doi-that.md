# 41: Phát hành một văn bản sửa đổi từ tệp thật và tra lại bản cũ

Status: needs-info

Blocked by: 13, 32, 34, 35, 40

Giai đoạn: P5

User story: 41, 45, 72, 73, 74, 75, 76, 77, 78, 81, 82, 83, 84, 87, 91, 108, 110

**Mục tiêu.** Khép kín J4 bằng một lần sửa đổi có nguồn thật, từ tải lên và xác minh tới khi người dùng nhìn thấy điều khoản đúng theo ngày.

**Phạm vi.** Chờ kết quả bàn giao có cấu trúc của B-06 và hai mốc văn bản thật được phép theo B-12, K-18. Chỉ nghiệm thu tích hợp trong môi trường tách biệt. Không tự bổ sung phần thiếu, thay đổi dataset hoặc yêu cầu mở rộng toàn bộ dữ liệu.

**Chủ trì và giao diện.** `documents` và `legal` liên kết khai báo với bản bàn giao qua adapter thật. `releases` nhận báo cáo từ worker và điều khiển phát hành. `documents` tra cứu bản đã kích hoạt qua AI.

**Seam kiểm thử.** Seam 2 → seam 1. Đối chiếu job, staging, báo cáo, thực hiện J4 qua Web và tra cứu REST bằng tài khoản khác. Ghi bằng chứng theo từng mốc trong Comments.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 53 sửa và kiểm, 54 kích hoạt, 52 tra |
| Backend/Domain Owner | 40 tệp, 13 ánh xạ, 34 xác minh, 09–10 release, 32 đọc |
| Integration Owner | 41 kiểm J4 trên Web qua 35 và tra lại bằng tài khoản khác |
| Acceptance Owner | 41 · S2→S1, hai mốc sửa đổi. Kiểm liên thông cơ cấu khi đủ mẫu |
| Dữ liệu và điều kiện kiểm | **Thật** · đầu ra B-06, bản sửa đổi B-12/K-18, nguồn đối chiếu. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [13](13-anh-xa-van-ban-that.md), [32](32-tra-cuu-va-mo-nguon.md), [34](34-doi-chieu-va-xac-minh.md), [35](35-dieu-hanh-release-tren-web.md), [40](40-tai-tep-theo-b06.md).
- Không có ticket phụ thuộc trực tiếp.
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [52](52-ui-user.md), [53](53-ui-legal-officer.md), [54](54-ui-admin.md).
- Phối hợp ngoài DAG với [36](36-co-cau-va-dau-moi.md).

Chờ đủ nguồn. Lần theo từ tệp tới bản dựng, trước và sau kích hoạt, thử sai hash và tra bằng tài khoản khác. Với mẫu cơ cấu phù hợp, kiểm liên thông đề xuất 36, kết quả xác minh 34, ánh xạ 13 và phát hành Web 35. Thiếu mẫu ghi riêng chưa kiểm, giữ đủ hai mốc J4 thật.

### Ghi chú nghiệm thu bổ sung · Embedding khi dựng vector

Khi Builder dựng vector cho bản sửa đổi J4, Ticket 41 phải kiểm ở S2 rằng dịch vụ embedding thật chạy trên CPU và tạo vector cho nội dung thay đổi. Đối chiếu model, phiên bản và số chiều với descriptor của Graph Release. Ghi vào `Comments` mã job, `release_id`, kết quả đối chiếu và log đã che dữ liệu riêng chứng minh lần chạy trên CPU. Phân biệt vector mới với vector tái dùng.

Thiếu bằng chứng cho bước dựng vector thì ghi **chưa kiểm**. Không dùng mock embedding, fixture hoặc kết quả mô phỏng để xác nhận đạt.

## Tiêu chí nghiệm thu

- [ ] Chọn văn bản có sửa đổi, kiểm tệp gốc, metadata và khai báo tác động có nguồn, đích, ngày. Theo dõi được từ kết quả chuẩn bị đã bàn giao tới đúng bản dựng, không tự đặt định danh hay quy tắc đánh số lại.
- [ ] Trước kích hoạt, Web pháp chế hiện thay đổi chưa phát hành và diff. Người dùng vẫn thấy bản cũ. Sai hash hoặc kiểm tra toàn vẹn thất bại không làm đổi active.
- [ ] Xác minh nguồn và quan hệ, duyệt đúng vai trò rồi ADMIN kích hoạt. Chỉ khi bản đã phát hành khớp mới bỏ dấu chờ. Tra hai ngày trả đúng hai phiên bản cùng đoạn nguồn. Giữ lịch sử, audit và căn cứ cũ. Thiếu mẫu thật thì ghi phần chưa kiểm, không kết luận từ fixture.

## Comments
