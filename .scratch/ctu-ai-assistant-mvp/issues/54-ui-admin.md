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
- Cấu hình model theo nhiệm vụ, lối vào Graph Release chung của 53, điều kiện kích hoạt và rollback, tiến độ tác vụ Builder và embedding.
- Audit Log chỉ đọc và dashboard giám sát cơ bản với sức khỏe dịch vụ, độ trễ, hàng đợi và tài nguyên GPU.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 54 thao tác ADMIN, tác vụ, log và giám sát |
| Backend/Domain Owner | 01 phiên có sẵn |
| Integration Owner | 29 tài khoản, 31 model, 35 lệnh, 36 cây và đề xuất, 37 lối vào J5, 38 audit, 42 đo |
| Acceptance Owner | 54 · Web, chế độ USER, không ghi hoặc thử kết nối |
| Dữ liệu và điều kiện kiểm | UI · fixture ADMIN, không tác động hệ thống thật. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [51](51-khung-ung-dung-va-dieu-huong.md).
- Không có ticket phụ thuộc trực tiếp.
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [03](03-mo-hinh-local.md), [06](06-kiem-tra-snapshot-thu.md), [07](07-dung-dieu-khoan-tren-staging.md), [09](09-xac-minh-va-phe-duyet-release.md), [10](10-kich-hoat-va-rollback-release.md), [29](29-cap-va-quan-ly-tai-khoan.md), [31](31-cau-hinh-model.md), [35](35-dieu-hanh-release-tren-web.md), [36](36-co-cau-va-dau-moi.md), [37](37-phan-loai-phan-hoi.md), [38](38-tra-cuu-audit.md), [41](41-phat-hanh-sua-doi-that.md), [42](42-giam-sat-tu-vet-run.md), [47](47-kiem-tra-quyen-va-an-toan.md).
- Phối hợp ngoài DAG với [53](53-ui-legal-officer.md).

Dùng lại danh sách, bộ lọc, chi tiết và trạng thái Graph Release do 53 sở hữu. Chỉ ADMIN thấy điều kiện vận hành, lý do chặn, kích hoạt, rollback, tác vụ và log kỹ thuật. Lối vào J5 mở hàng đợi của 53. Không tạo bản sao hoặc số chờ riêng.

### Phạm vi UI đã duyệt

| Nhóm | Màn hình và tương tác | Tích hợp sau UI |
|---|---|---|
| Tổng quan quản trị và tài khoản | Đi tới từng công cụ. Lối vào phản hồi mở hàng đợi của 53, mặc định lọc mục chuyển đến ADMIN. Không hiện số phản hồi riêng trên dashboard ADMIN. Lọc theo vai trò hoặc trạng thái. Nhập thử email, mật khẩu ban đầu minh họa, vai trò USER hoặc LEGAL_OFFICER, đơn vị và chức danh. Xem lỗi, đổi vai trò, khóa, mở khóa và hủy. Không thay phiên thật. | 29 cấp tài khoản và kiểm quyền. 51 giữ điều hướng. 37 nối lối vào J5. 47 kiểm chéo. |
| Đơn vị và đầu mối | Xem cây pháp lý chỉ đọc ở hai thời điểm. Tách tên hiển thị, liên hệ và đầu mối theo chủ đề. Tạo và theo dõi đề xuất mẫu, phân biệt thiếu căn cứ và chờ xác minh. 53 xem xét cùng đề xuất. Không sửa trực tiếp cấu trúc. | 36 quản lý vòng đời, kiểm cây và kết quả qua 20. 34 xác minh. Xem [quyết định 36](../reviews/ticket-ownership-audit.md#co-cau-36). |
| Cấu hình model | Chọn nhiệm vụ và profile, sửa endpoint mẫu rồi hủy. Phân biệt đầu vào lỗi, chưa thử, đang thử, kết quả thành công mẫu hoặc thất bại. Thử không đồng nghĩa đã lưu. Phân biệt local chạy chính với API model cho thử riêng. Không lộ bí mật, gọi model hoặc tự chuyển cloud. | 31 thử và lưu cấu hình. 03 cung cấp adapter. |
| Vận hành Graph Release · J6 | Gắn vào chi tiết chung của 53 theo cùng release_id. 54 sở hữu phần thao tác Approved → Active và Retired → Active. Ghi rõ người và thời điểm của từng bước trên mẫu, kể cả khi một ADMIN làm cả hai bước. Có mẫu chưa duyệt, bản trước không còn dùng được và lý do bị chặn. Không đổi active thật. | 10 chuyển đích. 35 nối Web và kiểm luồng chung. |
| Tác vụ và giám sát cơ bản | Từ tổng quan tới Builder hoặc embedding đang chạy, lỗi hoặc đã xong theo mẫu. Log kỹ thuật đã che. Xem dịch vụ, hàng đợi, p50/p95, GPU và KV cache. Phân biệt 0, chưa có số đo, dịch vụ lỗi. Không tự đặt ngưỡng SLA. | 35 nối tác vụ. 42 tổng hợp dữ liệu vận hành. 48 đo tải. |
| Audit Log | Lọc theo người, ngày và hành động. Xem đối tượng, kết quả và request_id minh họa, kể cả thao tác lỗi. Chỉ đọc. Không lộ khóa, dữ liệu riêng, chat hay memory. Tách khỏi log tác vụ. | 38 nối nhật ký. 47 kiểm phạm vi và che dữ liệu. |

### Hai mức nghiệm thu

**UI Acceptance.** Kiểm từng nhóm trên trình duyệt với fixture cô lập có nhãn, tách hồi quy 01–02. Ghi vai trò, kênh, kích thước, responsive, trạng thái, tương tác, điều hướng, bàn phím, focus và nhãn hỗ trợ. Kiểm mạng và bản build mặc định. Không ghi thật từ mẫu, không báo thành công giả, không xây Backend, API, DB, Builder hoặc chạy model thật cho fixture.

**Functional Acceptance.** Ticket chức năng nối API và cơ sở dữ liệu thật, kiểm quyền, nghiệp vụ, AI/KG khi áp dụng, lỗi, đọc lại và liên thông qua các seam gốc. Ghi bằng chứng riêng theo [quy ước](../README.md#acceptance). UI đạt không đóng phần chức năng.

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
