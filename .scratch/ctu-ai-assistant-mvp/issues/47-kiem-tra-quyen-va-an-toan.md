# 47: Kiểm quyền và bảo vệ dữ liệu khi có chỉ thị không đáng tin

Status: ready-for-agent

Blocked by: 05, 31, 34, 35, 36, 37, 38, 39, 42

Giai đoạn: P6

User story: 4, 36, 47, 55, 58, 61, 68, 70, 79, 84, 87, 90, 97, 100, 103, 106, 119

**Mục tiêu.** Tác giả kiểm toàn bộ đường đi của dữ liệu giữa các vai trò, từ yêu cầu đầu vào đến câu trả lời, vết run và trang quản trị. Lỗi quyền hoặc lộ nội dung phải được khắc phục và có ca hồi quy.

**Phạm vi.** NFR-SC-01 đến NFR-SC-04, NFR-PR-01. Dùng lại test từng lát, chỉ bổ sung các tình huống liên thông còn thiếu theo FUNCTIONAL_DESIGN §2 và SECURITY §6–9. Ca thử prompt injection là PROPOSED, nguyên tắc bảo vệ bắt buộc. Upload thật kiểm riêng ở 40.

**Chủ trì và giao diện.** `identity` kiểm quyền server, `runtime` và `retrieval` giới hạn công cụ, `answer` kiểm đầu ra. `operations` và `audit` chỉ trả dữ liệu phù hợp. Kiểm qua API hiện hữu, không thêm endpoint hoặc dịch vụ an ninh.

**Seam kiểm thử.** Seam 1. REST + SSE trên fixture riêng, hai chủ sở hữu, ba vai trò và hai kênh. Seam 2 kiểm phạm vi index ở bản dựng. Dùng adapter giả để mô phỏng đầu ra sai, không thay quyền, Policy hoặc Verifier.

## Tiêu chí nghiệm thu

- [ ] Đối chiếu từng chức năng MVP trong ma trận quyền trên API. Chế độ USER của ADMIN chỉ đổi giao diện. LEGAL_OFFICER duyệt được nhưng không kích hoạt, rollback hay đổi model. Cả ba vai trò tra được mọi văn bản đã phát hành.
- [ ] Thử chéo tài khoản với ID hội thoại, run, tin, thread, mục memory và bản xuất. Không đọc, theo dõi, hủy, resume, xóa hoặc gửi phản hồi thay người khác. ADMIN chỉ xem được số liệu đã lọc và đúng lượt chủ động gửi trong hàng đợi.
- [ ] Với chỉ thị thử vô hại trong câu hỏi, văn bản và memory, hệ thống coi chúng là dữ liệu. Không thực thi nội dung, không mở quyền công cụ, không chạy Cypher tự do, không xuất bản nháp. Chặn đầu vào quá hạn mức và kết quả sai schema. Escape nội dung khi hiển thị.
- [ ] Đối chiếu audit cho xác thực, tài khoản, vai trò, văn bản, metadata, build, duyệt, kích hoạt, rollback, cấu hình và model. Dùng dấu nhận biết giả để xác nhận log, vết run và trang giám sát không lộ bí mật, hội thoại hoặc memory.
- [ ] Đổi model embedding khi có release active. Lượt hiện tại và lượt mới trên bản cũ vẫn dùng đúng cấu hình cũ. Chỉ dùng vector mới sau khi dựng, duyệt và kích hoạt bản tương thích.
- [ ] Kiểm dữ liệu cá nhân không đi vào KG, vector index, cloud, đánh giá hay huấn luyện. Chạy lại ca lỗi với CI cô lập, ghi kết quả cho từng nhóm quyền, không lưu payload riêng tư.

## Comments
