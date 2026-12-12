# 10: Đổi Graph Release và rollback khi vẫn có lượt đang chạy

Status: ready-for-agent

Blocked by: 02, 09

Giai đoạn: P2

User story: 51, 84, 91, 92, 93, 94, 109, 110

**Mục tiêu.** ADMIN chuyển sang release đã duyệt hoặc quay lại bản trước. Lượt đã bắt đầu tiếp tục trên đúng bản cũ, lượt mới nhận bản vừa kích hoạt.

**Phạm vi.** J6, FR-AD-06, NFR-DT-04 và R1' theo ADR-0005. Dùng hai instance Neo4j Community. Cách bật, tắt đích là PROPOSED. Không cho client chỉ định đích, nhận kết nối hoặc điều khiển Docker.

**Chủ trì và giao diện.** Backend `releases` nhận lệnh REST và điều khiển con trỏ PostgreSQL. `conversations` giữ, nhả đích qua registry, truyền tham chiếu cho AI trong tiến trình. Bản chiếu tổ chức do Builder xuất. Backend không truy vấn Neo4j.

**Seam kiểm thử.** Seam 1 qua REST và SSE thật, dùng adapter chat giả giữ chậm một lượt. Seam 2 dựng hai release thử trên hai Neo4j và PostgreSQL thật, adapter embedding giả. Quan sát ID release ở hai lượt, trạng thái job và bản chiếu sau mỗi lần chuyển. Dùng bản chiếu tối thiểu của 07 và 09, chưa cần lịch sử tổ chức ở 08.

## Tiêu chí nghiệm thu

- [ ] Chỉ ADMIN kích hoạt `Approved → Active` và rollback `Retired → Active`. Từ chối LEGAL_OFFICER, USER, trạng thái sai, đích chưa sẵn sàng hoặc lệch descriptor. Một ADMIN có thể vừa duyệt vừa kích hoạt, mỗi bước ghi riêng người và thời điểm vào descriptor và audit.
- [ ] Chuyển con trỏ, đưa active cũ về `Retired`, cập nhật bản chiếu tổ chức đúng `org_id` và audit nhất quán. Lỗi giữa chừng giữ bản cũ. Không ghi đè lịch sử hay sửa nội dung release. Giữ descriptor mọi release.
- [ ] Nhận run đồng thời với chuyển đích vẫn ghim một `release_id`, instance và cấu hình embedding suốt lượt. SSE và kết quả lưu khớp nhau. Lượt mới dùng active mới. Kiểm thêm trường hợp tra cứu độc lập ở 32.
- [ ] Không cấp đích cho build hoặc tắt khi còn người đọc, kể cả run chờ làm rõ khi có luồng đó. Nhả khi kết thúc. Kiểm thêm hủy, hết hạn và dọn lượt chờ ở 19, 25. Khi không cần build hay rollback và hết người đọc, tắt đích rảnh, giữ volume.
- [ ] Rollback nhanh bật lại instance trước còn nguyên, kiểm sẵn sàng và chuyển lại không qua Builder. Ghi thời gian thực tế và đánh dấu các câu trả lời theo release lỗi. Đích đã ghi đè không được chuyển nhầm, phải dựng lại và xác minh từ snapshot còn lưu.

## Comments
