# 54: Giao diện ADMIN

Status: ready-for-agent

Blocked by: 51

Giai đoạn: UI First · [Quy ước UI-only](../README.md#ui-only)

User story: 87, 89–100, 103

## Mục tiêu

ADMIN có thể đi từ tổng quan đến từng màn hình quản trị trên Web, xem điều kiện vận hành Graph Release và nhận biết sự cố qua số liệu mẫu.

## Phạm vi

Dùng khung [51](51-khung-ung-dung-va-dieu-huong.md) và fixture riêng theo [FUNCTIONAL_DESIGN §2 và §5.2](../../../docs/FUNCTIONAL_DESIGN.md). ADMIN dùng chung khu vực pháp chế của [53](53-ui-legal-officer.md). Hai ticket triển khai độc lập, 54 chỉ phụ trách phần quản trị và vận hành release.

## Thành phần giao diện

- Dashboard quản trị, danh sách tài khoản, biểu mẫu cấp tài khoản và vai trò, cây đơn vị theo thời điểm và đầu mối theo chủ đề.
- Cấu hình model theo nhiệm vụ, danh sách Graph Release, chi tiết kích hoạt và rollback, tiến độ tác vụ Builder và embedding.
- Audit Log chỉ đọc và dashboard giám sát cơ bản với sức khỏe dịch vụ, độ trễ, hàng đợi và tài nguyên GPU.

## Tiêu chí nghiệm thu

- [ ] ADMIN mở được từng khu vực từ dashboard. USER, LEGAL_OFFICER và ADMIN đang ở chế độ USER không thấy khu vực quản trị. Chuyển lại vẫn đúng tài khoản. Phân biệt đang tải, chưa có dữ liệu và lỗi.
- [ ] Lọc tài khoản theo vai trò hoặc trạng thái. Xem trước cấp USER hoặc LEGAL_OFFICER, đổi vai trò, khóa và mở khóa. Biểu mẫu báo lỗi đầu vào và hủy được, không đổi phiên hay trạng thái tài khoản thật.
- [ ] Chọn hai mốc để xem cây đơn vị mẫu chỉ đọc. Tách tên hiển thị, liên hệ và đầu mối gợi ý theo chủ đề khỏi cơ cấu pháp lý. Đề xuất đổi cơ cấu có ô căn cứ và trạng thái chờ xác minh, không sửa trực tiếp cây.
- [ ] Chọn thử profile theo nhiệm vụ, sửa endpoint mẫu rồi hủy để trở về giá trị ban đầu. Phân biệt local chạy chính với API model chỉ cho bộ thử riêng được phép theo [ADR-0001](../../../docs/adr/0001-hai-che-do-mo-hinh.md). Không tự chuyển sang cloud, lộ khóa hoặc báo kết nối thành công.
- [ ] Phân biệt xác nhận nội dung với kích hoạt `Approved → Active` và rollback `Retired → Active`. Chỉ xem trước thao tác hợp lệ, nêu lý do khi bản trước không còn khả dụng. Thấy riêng người và thời điểm từng bước trên mẫu. Không đổi bản active.
- [ ] Lọc Audit Log theo người, thời gian hoặc hành động, mở đúng đối tượng, kết quả và `request_id`. Không có nút sửa, xóa nhật ký. Audit và log tác vụ không lộ bí mật, dữ liệu nhạy cảm, nội dung chat hay bộ nhớ.
- [ ] Từ dashboard mở được tác vụ đang chạy hoặc lỗi. Trang giám sát hiển thị sức khỏe dịch vụ, p50/p95, hàng đợi, GPU và KV cache theo fixture. Phân biệt giá trị 0 với trạng thái chưa có số liệu. Không báo hệ thống khỏe khi thiếu dữ liệu.

## Seam kiểm thử

Trên trình duyệt, kiểm menu ba vai trò và hai chế độ ADMIN. Dùng fixture tài khoản bị khóa, hai cây đơn vị, release chưa duyệt và đã duyệt, bản không thể rollback, nhật ký đã che, dịch vụ lỗi và GPU thiếu số liệu. Hủy biểu mẫu, tải lại và kiểm tra mạng để xác nhận không ghi dữ liệu, không thử kết nối. Hợp đồng thật kiểm tại Seam 1 ở các ticket tương ứng.

## Ngoài phạm vi

Không thay RBAC, cấp tài khoản, lưu cấu hình, gọi model, điều hành release, đọc log hay đo hệ thống thật (10, 29, 31, 35–36, 38, 42, 47). Không xây màn hình sao lưu, khôi phục, chọn model chính thức hay đặt SLA.

## Comments
