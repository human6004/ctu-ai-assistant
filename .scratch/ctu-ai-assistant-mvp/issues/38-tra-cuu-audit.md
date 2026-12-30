# 38: Tra lại ai đã thay đổi tài khoản và cấu hình

Status: done

Blocked by: 29

Giai đoạn: P5

User story: 58, 85, 89, 100, 103

**Mục tiêu.** ADMIN tìm một thao tác trên Web, xem kết quả theo người, thời điểm, đối tượng và mã yêu cầu mà không thấy nội dung riêng tư.

**Phạm vi.** NFR-SC-03, SECURITY §7. Tra cứu audit chỉ ghi thêm, phân trang theo cursor (PROPOSED). Quyền LEGAL_OFFICER đọc audit văn bản (story 85) còn PROPOSED, không mặc định cấp.

**Chủ trì và giao diện.** `admin` gọi API `operations` đọc nhật ký do `audit` ghi từ các thao tác. Ghi nhận cùng giao dịch khi thành công, ghi lỗi riêng nếu giao dịch hủy là phương án PROPOSED.

**Seam kiểm thử.** Seam 1. Đăng nhập, đổi mật khẩu, tạo và khóa tài khoản thành công hoặc thất bại, lọc và duyệt qua nhiều trang. Khi các luồng khác có mặt, kiểm thêm bằng 47.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 54 Audit Log |
| Backend/Domain Owner | 38 truy vấn qua operations. Mỗi lệnh tự ghi audit |
| Integration Owner | 38 nối bộ lọc, phân trang và chi tiết chỉ đọc |
| Acceptance Owner | 38 · S1, che dữ liệu, cấm sửa hoặc đọc trái quyền |
| Dữ liệu và điều kiện kiểm | **Thử** · sự kiện thành công và thất bại. 47 kiểm chéo. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [29](29-cap-va-quan-ly-tai-khoan.md).
- Ticket phụ thuộc trực tiếp gồm [47](47-kiem-tra-quyen-va-an-toan.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [54](54-ui-admin.md).

Chỉ nối lọc và chi tiết đã che vào 54. Từng lệnh tự ghi. Kiểm thiếu quyền và không có thao tác sửa xóa.

## Tiêu chí nghiệm thu

- [x] Tìm lại đúng người, thời điểm, hành động, đối tượng, kết quả và `request_id`. Không ghi nhận thành công giả sau giao dịch lỗi. Có thể tra sự kiện cấu hình cùng chuẩn qua dữ liệu thử.
- [x] Không có thao tác sửa/xóa thủ công nhật ký. Không cho USER hoặc LEGAL_OFFICER đọc audit quản trị. Từ chối cả khi gọi REST trực tiếp.
- [x] Đối chiếu dữ liệu thử chứa email, điện thoại, CCCD, số tài khoản và secret. Không thấy giá trị nhạy cảm, nội dung chat hay memory trong nhật ký hoặc log kỹ thuật.

## Comments

### 22/12/2026 · Nghiệm thu trên nhánh codex/38-audit-log

Gốc `1438bbe`, Ticket 29 đã merge qua PR #23. [Bằng chứng, ma trận và cách chạy lại](../evidence/38/README.md) · [Review độc lập](../evidence/38/review.md) · [Hợp đồng](../../../docs/API_DESIGN.md#nhật-ký-thao-tác-ở-ticket-38).

- AC1 đạt. Đối chiếu cả sáu trường qua danh sách, chi tiết và PostgreSQL. Kiểm đăng nhập, mật khẩu, cấp trùng, khóa, mở khóa, đổi quyền, sự kiện cấu hình thử, biên ngày và cursor trùng thời điểm. Lỗi ngay khi COMMIT chỉ còn failure và phiên đích vẫn dùng được.
- AC2 đạt. USER và LEGAL_OFFICER bị từ chối trên hai tuyến khi gọi REST trực tiếp. Phiên không hợp lệ, kể cả hết hạn lúc chờ đọc, không nhận dữ liệu. Không có thao tác sửa hoặc xóa, role ctu_api cũng bị từ chối ở DB.
- AC3 đạt. Đối chiếu dấu nhạy cảm thử trên DB, API, log kỹ thuật và DOM. Kiểm trường lạ trong dữ liệu cũ, đổi tài khoản, phản hồi trễ, mất mạng, thử lại, F5 và sáu độ rộng Chromium. Chỉ trả mã định danh, không tra email trong Audit Log.
- Trước review cuối, Pytest 133/133, Node 20/20, Chromium preview 221/221 và production 29/29. Sau sửa viền focus kiểm lại 19 ca ADMIN preview và 7 ca Audit Log production. Các bước CI cục bộ và audit phụ thuộc đạt. Không thay nhãn PROPOSED. Ticket 47 vẫn kiểm chéo các module khi có.

### 23/12/2026 · Nghiệm thu cuối

- Standards và Spec Compliance đã đọc lại sau sửa. Kiểm vai trò và hạn phiên sau khóa, kể cả khi không có UUID hoặc cursor. Đủ 12/12 tổ hợp chờ đọc và 2/2 ca chờ khóa dòng phiên. Đọc lại cursor sau khi chèn sự kiện mới không lặp dòng. [Phát hiện và tái hiện](../evidence/38/review.md#review-cuối-ngày-23122026).
- Chạy lại toàn bộ trên mã cuối. Pytest 145/145, Node 20/20, Chromium preview 221/221, production 29/29. Kiểm tĩnh, hợp đồng, image, migration và audit phụ thuộc đạt. Giữ nguyên ba tiêu chí, nhãn PROPOSED và phạm vi kiểm chéo của Ticket 47.
