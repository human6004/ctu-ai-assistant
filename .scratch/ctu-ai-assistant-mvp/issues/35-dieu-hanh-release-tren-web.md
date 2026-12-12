# 35: Dựng, phê duyệt và đổi Graph Release từ Web

Status: ready-for-agent

Blocked by: 10

Giai đoạn: P5

User story: 81, 82, 83, 84, 87, 91, 92, 93, 99, 104, 109, 110

**Mục tiêu.** Người phụ trách phát hành theo dõi bản dựng tới kết quả, kiểm tra thay đổi và thực hiện đúng bước của mình trong J6.

**Phạm vi.** FR-LO-09, FR-AD-06. Đưa luồng job và R1′ lên Web với snapshot thử đã chuẩn bị. Không phụ thuộc upload. Thông báo release mới (story 104) là Could-have, không thuộc nghiệm thu.

**Chủ trì và giao diện.** `legal` dùng API `releases` cho Graph Release. `admin` đọc tiến độ và log tác vụ Builder, embedding qua `operations`. Mọi lệnh đổi đích đi qua backend.

**Seam kiểm thử.** Seam 1 và 2. Chạy job fixture với hai instance Neo4j, embedding giả thành công và lỗi. Thử bằng các vai trò trên Web rồi tải lại, kiểm run giữ chậm bằng SSE.

## Tiêu chí nghiệm thu

- [ ] LEGAL_OFFICER và ADMIN xem danh sách, chạy Builder, theo dõi trạng thái, xem lỗi, báo cáo kiểm tra, mốc so sánh và diff trước khi xác nhận `Verified`. Chỉ ADMIN xem trang quản trị Tác vụ với tiến độ và log kỹ thuật đã che.
- [ ] Chỉ hiện và cho phép thao tác hợp lệ theo vai trò, trạng thái. Gọi thẳng API cũng không vượt quyền. Một ADMIN tự xác nhận rồi kích hoạt được, hai dấu người và thời gian hiện riêng.
- [ ] Đổi release khi có lượt đang xử lý, kiểm ID cũ và mới. Rollback bản trước còn nguyên rồi tải lại, chỉ một active đúng với registry. Nếu dựng lỗi, đích bị giữ, descriptor lệch hoặc bản trước đã bị ghi đè, hiển thị lý do và giữ active an toàn.

## Comments
