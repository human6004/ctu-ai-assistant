# Review độc lập · Ticket 38

Hai reviewer tách ngữ cảnh, đọc diff so với `1438bbe` và file mới. Cả hai rà tĩnh, sau đó đọc lại các sửa đổi. Kết quả chạy do phiên triển khai kiểm riêng, xem [ma trận](README.md).

## Standards Review

| Phát hiện | Xử lý và bằng chứng |
|---|---|
| Chi tiết dùng UTC thô dưới nhãn giờ Việt Nam | Tái hiện trong Chromium. Dòng thử lúc 17:00 UTC ngày 30/11 hiện 01/12 trong danh sách nhưng 30/11 ở chi tiết. Dùng cùng bộ định dạng, giữ ISO ở thuộc tính dateTime. Ca lọc kết hợp kiểm 00:00:00 ngày 01/12. |
| Ca biên ngày có thể lấy nhầm login nếu đồng hồ trùng khoảng thử | Lọc thêm hành động cấu hình để tách fixture. Ca chờ khóa bảng kiểm pg_locks, sau đó đặt hết hạn trực tiếp trước khi thả khóa. Không cần đợi đồng hồ hết hạn. |
| Gợi ý hiển thị UUID trong danh sách tài khoản để đối chiếu từ email | Chưa áp dụng. Giữ nguyên màn Accounts theo yêu cầu. Audit chỉ hiển thị mã định danh. |
| Tài liệu cũ còn nói chỉ chủ DB đọc audit | Sửa README, API_DESIGN, CODEBASE_DESIGN, DATABASE_DESIGN và mô tả test. |

Không thấy vi phạm ranh giới module, giao dịch hoặc quyền DB sau sửa. Dùng lại kiểm quyền, cơ chế đồng ý và xử lý phiên 29. Không thêm thư viện hay hạ tầng logging. Dùng chung bước thiết lập DB cũ và hàm đối chiếu sự kiện giữa các ca hồi quy. Thử quét lớp image, import và chu trình theo 05.

## Spec Compliance Review

| Phát hiện | Xử lý và bằng chứng |
|---|---|
| Phiên có thể hết hạn khi truy vấn còn chờ | Khóa bảng, gọi hai tuyến, xác nhận cả hai từng trả thành công sau hạn. Kiểm phiên lại khi đọc xong, không giữ khóa phiên suốt truy vấn. Hai ca trả 401. |
| change_config không có UUID bị ghi thành account | Tái hiện qua audit.record và GET. Ghi configuration khi không có mã đích. Không thêm API ghi cấu hình. |
| Thiếu kiểm xuyên suốt qua REST ở một số ca cũ | Giữ kiểm DB, bổ sung đối chiếu danh sách và chi tiết bằng ADMIN, kể cả đổi mật khẩu, tạo trùng, khóa, mở khóa, đổi quyền, lỗi và rollback. Ca HTTPS ép lỗi sau INSERT khi COMMIT, kiểm cả trạng thái tài khoản đích. |
| Giờ chi tiết không đồng nhất | Cùng phát hiện Standards. Kiểm fixture giao ngày tại UTC+7. |
| Phản hồi muộn sau đổi tài khoản | Giữ phản hồi chi tiết thật, đăng xuất và đổi sang USER từ thẻ khác. Kiểm DOM sau khi phản hồi cũ tới, trước và sau F5. |

Ba tiêu chí gốc giữ nguyên. Quyền audit văn bản của LEGAL_OFFICER chưa cấp. Ticket 47 vẫn kiểm các luồng chưa có. Dữ liệu thử không chứng minh đã tích hợp cấu hình hay Memory thật.

## Các vòng thử

- TDD bắt đầu bằng yêu cầu ADMIN đọc sự kiện qua HTTP và nâng DB 004. Trước thay đổi, thiếu API và không có DDL 005. Các vòng tiếp theo thêm chi tiết, lọc, cursor và kiểm dữ liệu cũ. Biến thể hàng cũ chứa nhãn sai cột từng làm hỏng phản hồi. Hiện trường lạ trả null, các trường còn lại giữ nguyên.
- Chromium bản thường ban đầu chưa có lối vào Audit Log. Sau khi nối SDK, kiểm tiếp bộ lọc, mất mạng, phản hồi đảo thứ tự, đổi thẻ và 6 kích thước. Hai lỗi thiết lập kiểm thử đã sửa. Chọn combobox theo vai trò với tên chính xác vì nhãn chứa cả option. Thẻ mới dùng chung cookie nên cần đăng xuất phiên hiện hành trước khi nhập tài khoản mới.
- Không đưa log thất bại, ảnh lỗi tự động, cookie hay thông tin xác thực vào bộ bằng chứng.

### Kiểm sau review

- Đo trực tiếp mép dưới viền focus và vị trí dòng đầu khi mở bằng Enter. Trước sửa, Chromium xác nhận viền chồng lên vùng chữ. Bổ sung khoảng cách bằng token `--space-3` riêng cho summary đang mở của Audit Log. Kiểm lại cả sáu độ rộng, production và preview.
- Một lượt chạy lại Pytest trượt ca CI có sẵn `test_failed_assertion_does_not_print_credentials` với thông báo `Diagnostic probe did not exercise the failure path`. Đây là ca tạo lỗi trong tiến trình con. Không ghi đầu ra thô của tiến trình đó. Chạy riêng ba lần đều qua. Chưa xác định được nguyên nhân trượt đơn lẻ. Không sửa probe hoặc giảm assertion.

## Review cuối ngày 23/12/2026

Hai hướng review độc lập đọc mã và đối chiếu lại sau sửa. Số dòng dưới đây theo bản cuối. Các ca hồi quy chạy trên PostgreSQL thật. Reviewer kiểm tĩnh, người triển khai chạy kiểm thử.

| Mức và hướng | Vị trí | Tái hiện và kết quả |
|---|---|---|
| P2 · Spec | `backend/operations.py:92–105`, `tests/api/test_identity.py:1192` | Giữ khóa bảng khi đang tra cứu, hạ ADMIN thành USER mà không xóa phiên rồi thả khóa. Trước sửa, hai tuyến vẫn trả dữ liệu. Kiểm lại vai trò trước khi trả, cả hai nhận 403. Phiên thu hồi hoặc hết hạn nhận 401. |
| P2 · Standards và Spec | `backend/identity.py:154–175`, `tests/api/test_identity.py:1243` | Giữ FOR UPDATE trên dòng phiên cho đến sau hạn, không sửa dòng. PostgreSQL đã xét điều kiện thời gian trước khi chờ FOR SHARE. Hai ca trượt. Đưa kiểm hạn ra ngoài CTE MATERIALIZED để kiểm sau khi có khóa. Danh sách và chi tiết cùng trả 401. Giữ hợp đồng boolean của session_active cho Ticket 04. |
| P3 · Standards | `client/src/admin/Audit.tsx:28,48`, `AuditPreview.tsx:24` | UI từng suy kết quả từ chuỗi mô tả lỗi. Production dùng trực tiếp result của SDK. Chỉ preview chuyển mẫu sang cùng kiểu hiển thị. |
| P3 · Cả hai khi kiểm lại | `backend/operations.py:92–105`, `tests/api/test_identity.py:1189–1228` | Lặp ca khóa bảng với cursor hoặc UUID không tồn tại. Trước sửa, 6/12 ca trả lỗi tài nguyên trước khi kiểm lại quyền, cho phép phân biệt mã tồn tại. Hoãn trả 404/422 cho tới sau kiểm quyền. Đủ 12/12 ca trả 401/403 đúng với phiên và quyền, kể cả khi thiếu mã. |

Hai reviewer đã đọc lại phần xử lý HTTPException và ma trận 12 ca, không còn phát hiện mở trong phạm vi. Nhóm kiểm audit trong test_identity đạt 22/22. Kiểm thêm ADMIN chưa đồng ý, chèn sự kiện mới hơn giữa hai trang và đọc lại cùng cursor. Một lần đọc lại không thêm hàng audit. Các lệnh nghiệp vụ riêng có request_id riêng, không suy diễn rằng mọi lệnh đều hỗ trợ idempotency.

### Điều tra lần trượt trung gian

- Probe tại `tests/ci/test_diagnostics.py:34` chỉ báo khi mã thoát khác 1 hoặc thiếu AssertionError. Nhánh phát hiện lộ dấu thử có thông báo khác. Log cũ không lưu đầu ra con, không tìm thấy sự kiện hệ thống đủ để quy nguyên nhân. Chạy riêng thêm 6 lượt đều đạt. Theo dõi kết quả tiến trình con thêm 3 lượt, cả ba có mã thoát 1, có AssertionError, không có dấu thử. Không đổi cấu hình, assertion hoặc test CI. Chưa tái hiện lỗi cũ.
- Lượt preview sau gián đoạn nhận HTTP 200 nhưng phần thân rỗng. Chromium chờ ô Email đến hết hạn. Kiểm trong container thấy `/srv/index.html`, logo và ảnh nền đều 0 byte, trong khi bản build tại chỗ có HTML 749 byte. Dừng lượt lỗi. Dựng lại hai stage web và proxy bằng `--no-cache-filter web,proxy`, xác minh HTML 749 byte và logo khác rỗng, chạy lại từ đầu. Không đổi mã hoặc timeout cho lỗi môi trường này.
