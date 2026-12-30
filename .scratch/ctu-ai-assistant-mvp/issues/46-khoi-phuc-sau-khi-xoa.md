# 46: Khôi phục bản cũ mà không làm sống lại dữ liệu đã xóa

Status: ready-for-agent

Blocked by: 44, 45

Giai đoạn: P6

User story: 47, 51, 55, 58, 60, 79, 101, 102, 108

**Mục tiêu.** ADMIN khôi phục được một bản sao mã hóa và chỉ mở lại hệ thống khi yêu cầu xóa của mọi chủ sở hữu vẫn có hiệu lực.

**Phạm vi.** J-03 CONFIRMED, quy trình nhật ký tối thiểu PROPOSED theo DEPLOYMENT §4. Thực hiện một lần kiểm phục hồi cô lập. Diễn tập định kỳ nằm ngoài luận văn.

**Chủ trì và giao diện.** `restore` dùng lại lệnh xóa và dọn của backend, `pg_restore` và job Builder. Tạm ngừng API và worker thông thường, chỉ chạy phần cần thiết trong môi trường phục hồi trước khi mở truy cập.

**Seam kiểm thử.** Bổ trợ bằng script thật trên bản sao thử mã hóa của hai tài khoản. Seam 2 đối chiếu bản dựng lại. Seam 1 kiểm sau phục hồi trong vùng cô lập, gồm đọc, xuất, hàng đợi và resume.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | — |
| Backend/Domain Owner | 46 khôi phục, 44 dọn, 45 bản lưu |
| Integration Owner | 46 nối restore, dựng lại, dọn rồi mở truy cập |
| Acceptance Owner | 46 · S2+S1, dừng khi lỗi, không hồi sinh dữ liệu đã xóa |
| Dữ liệu và điều kiện kiểm | **Thử** · bản sao mã hóa, hai chủ, pg_restore và Builder thật. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [44](44-don-du-lieu-het-han.md), [45](45-sao-luu-va-giu-nguon.md).
- Không có ticket phụ thuộc trực tiếp.

Sau khi khôi phục, kiểm lại cả hàng đợi J5, ghi chú và lịch sử xử lý để phát hiện nội dung đã xóa còn đọc được.

## Tiêu chí nghiệm thu

- [ ] Giải mã, `pg_restore --exit-on-error` vào PostgreSQL cô lập. Kiểm descriptor, tệp và hash. Dựng và xác minh lại đồ thị từ snapshot, kiểm trích dẫn cũ truy được nguyên văn. Không ghi đè nhật ký hiện hành bằng bản cũ.
- [ ] Sao lưu trước, sau đó xóa một hội thoại có phản hồi và một mục memory. Khôi phục bản cũ, áp dụng dấu theo chủ sở hữu, phạm vi và mốc xóa rồi dọn hết hạn hai lần. Không còn tin, Citation, tóm tắt, checkpoint, phản hồi hay mục đã xóa. Dữ liệu khác và tài khoản thứ hai còn nguyên.
- [ ] Thử xóa toàn bộ memory, tạo lại cùng khóa sau mốc xóa rồi sao lưu mới. Khôi phục bản mới giữ được giá trị mới. Không tái tạo mục cũ từ checkpoint.
- [ ] Thiếu, hỏng hoặc không xác nhận được nhật ký mới nhất, lỗi giải mã, xóa hay đối soát đều dừng trước khi mở truy cập. Ghi bằng chứng mở lại thành công và ca buộc giữ đóng, không lưu khóa hay dữ liệu riêng trong Comments.

## Comments
