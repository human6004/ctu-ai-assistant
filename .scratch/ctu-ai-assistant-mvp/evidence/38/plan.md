# Ticket 38 · Thiết kế và kế hoạch kiểm

Gốc `1438bbe`, sau PR #23. 29 đã done. Không đổi phân công hoặc nhãn quyết định.

- CONFIRMED theo NFR-SC-03, G-04, SECURITY và Seam 1. Backend kiểm quyền, audit chỉ thêm, bảo vệ dữ liệu riêng. ADMIN trên Web, chế độ USER chỉ đổi giao diện.
- PROPOSED. Tận dụng cursor UUID của mẫu tìm tài khoản, giao dịch của 01/29 và API dưới /api/v1. Story 85 chưa cấp quyền. Chưa có lý do đổi kiến trúc hoặc bổ sung ADR.
- Chưa có module cấu hình thật. Chỉ dùng sự kiện thử. Việc kiểm chéo các luồng khác thuộc 47. Không quyết định thay các mục TBD.

## Các bước

- [x] Ghi baseline CI 05 và hai bản Chromium. Giữ Compose tách biệt.
- [x] Seam 1, REST qua PostgreSQL. Từ đăng nhập và cấp tài khoản lấy X-Request-ID, đọc danh sách POST /admin/audit/search và GET /admin/audit/{request_id}. Kiểm 401/403/404, không có sửa xóa. Dùng lại kiểm phiên, consent và hạn mức. 005 chỉ cấp SELECT sáu cột, thêm chỉ mục thời gian và UUID. Kiểm nâng cấp, lặp, lỗi DDL.
- [x] Lọc actor, đối tượng, hành động, kết quả, mã yêu cầu và thời gian có múi giờ [từ, đến). Sắp xếp giảm theo (occurred_at, request_id), lấy thêm một hàng. Giới hạn 1–100, mặc định 20. Thử nhiều trang trùng giờ. Kiểm giá trị lạ trong cột text cũ và lỗi giao dịch. Không cập nhật lịch sử.
- [x] Nối UI 54 qua transport và SDK. Giữ nguồn mẫu riêng cho preview. Kiểm qua proxy, Back/Forward/F5, đổi phiên, phản hồi chậm, lỗi, retry và sáu độ rộng. Tránh ghi bộ lọc hoặc audit vào lịch sử trình duyệt.
- [x] Kiểm toàn bộ CI, hai hướng review, lưu bằng chứng và cập nhật tracker sau nghiệm thu.
