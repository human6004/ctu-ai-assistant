# 33: Sửa khai báo văn bản và xem lại lịch sử trước phát hành

Status: ready-for-agent

Blocked by: 01

Giai đoạn: P5

User story: 72, 73, 76, 77, 87

**Mục tiêu.** LEGAL_OFFICER và ADMIN quản lý văn bản trên Web, biết thông tin nào đã sửa và phần nào người dùng đang tra được.

**Phạm vi.** FR-LO-01 đến FR-LO-04, FR-AD-04, NFR-DT-01. Dùng bản khai, tệp đã có và mốc phát hành dựng bằng fixture. Phương án A ở DATABASE_DESIGN §6 là PROPOSED. Metadata cuối TBD. Chưa có endpoint upload hoặc xử lý tệp thô ở lát này.

**Chủ trì và giao diện.** `legal` gọi REST của `documents` để lọc, thêm và sửa khai báo trong registry. `files` lưu theo SHA-256 trên volume, PostgreSQL giữ đường dẫn, hash, quyền sử dụng và kết quả kiểm. `audit` ghi cùng thay đổi.

**Seam kiểm thử.** Seam 1. Tài khoản ba vai trò, PostgreSQL thật, File Storage tạm và hai khai báo cùng tệp. Kiểm sau tải lại danh sách và lịch sử.

## Tiêu chí nghiệm thu

- [ ] Hai vai trò nghiệp vụ tìm/lọc được văn bản, mở tệp đã cho phép, xem và sửa loại, số ký hiệu, trích yếu, cơ quan, người ký, các ngày, tình trạng hiệu lực, lĩnh vực, đối tượng, phạm vi và thông tin nguồn theo mẫu thử. USER bị từ chối.
- [ ] Khai báo tác động ghi được nguồn gây tác động nếu có, đích văn bản hoặc đơn vị pháp luật, loại, ngày áp dụng, căn cứ và tình trạng xác minh. Không biến đích mơ hồ thành tác động đã xác nhận.
- [ ] Mỗi sửa đổi thêm một bản có `recorded_at`, người sửa và audit. Hiện “đã sửa, chưa phát hành” khi khác mốc phát hành. Tệp trùng hash không tạo bản nội dung khác. Thay khai báo không đổi nội dung câu trả lời đang phục vụ.
- [ ] Xóa do nhập sai là xóa mềm, cần lý do và giữ lịch sử. Văn bản hết hiệu lực vẫn tra được trong lịch sử. Không cho sửa tay Neo4j hoặc tự đổi quyền công bố khi thay metadata.

## Comments
