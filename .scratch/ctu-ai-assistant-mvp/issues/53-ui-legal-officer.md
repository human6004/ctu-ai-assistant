# 53: Giao diện LEGAL_OFFICER

Status: ready-for-agent

Blocked by: 51

Giai đoạn: UI First · [Quy ước UI-only](../README.md#ui-only)

User story: 71–84, 87, 103

## Mục tiêu

Từ tổng quan pháp chế, LEGAL_OFFICER và ADMIN có thể lần theo cảnh báo tới văn bản, đối chiếu căn cứ, xem điều kiện phê duyệt Graph Release và rà soát một phản hồi mẫu.

## Phạm vi

Khu vực pháp chế trên Web trong khung [51](51-khung-ung-dung-va-dieu-huong.md), theo [FUNCTIONAL_DESIGN §2, §5.2 và J4–J6](../../../docs/FUNCTIONAL_DESIGN.md). Dùng fixture riêng cho văn bản, đoạn nguồn, báo cáo, release và phản hồi. Trường metadata minh họa theo story 72, danh sách cuối vẫn TBD.

## Thành phần giao diện

- Dashboard pháp chế, danh sách có bộ lọc, chi tiết văn bản, biểu mẫu metadata, dòng thời gian phiên bản và quan hệ pháp lý.
- Màn hình đối chiếu nguyên văn, lỗi và đề xuất chờ xác minh. Danh sách Graph Release, trạng thái dựng, báo cáo kiểm tra, chênh lệch và bước phê duyệt nội dung.
- Hàng đợi phản hồi, chi tiết lượt được chia sẻ, phân loại và ghi chú xử lý.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 53 pháp chế, hàng đợi J5 và màn hình Graph Release chung |
| Backend/Domain Owner | 01 phiên có sẵn |
| Integration Owner | 33 khai báo, 34 xác minh cả đề xuất từ 36, 35 J6, 37 phản hồi, 40 upload |
| Acceptance Owner | 53 · Web, ba vai, hủy, tải lại, không ghi |
| Dữ liệu và điều kiện kiểm | UI · fixture pháp chế, không chạy Builder hoặc ghi thật. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [51](51-khung-ung-dung-va-dieu-huong.md).
- Không có ticket phụ thuộc trực tiếp.
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [06](06-kiem-tra-snapshot-thu.md), [07](07-dung-dieu-khoan-tren-staging.md), [08](08-doi-chieu-quan-he-phap-ly.md), [09](09-xac-minh-va-phe-duyet-release.md), [10](10-kich-hoat-va-rollback-release.md), [12](12-tiep-nhan-snapshot-that.md), [13](13-anh-xa-van-ban-that.md), [28](28-phan-hoi-va-tim-lai-can-cu.md), [33](33-khai-bao-van-ban.md), [34](34-doi-chieu-va-xac-minh.md), [35](35-dieu-hanh-release-tren-web.md), [36](36-co-cau-va-dau-moi.md), [37](37-phan-loai-phan-hoi.md), [40](40-tai-tep-theo-b06.md), [41](41-phat-hanh-sua-doi-that.md), [47](47-kiem-tra-quyen-va-an-toan.md), [50](50-doi-chieu-nghiep-vu-tren-tap-that.md).
- Phối hợp ngoài DAG với [54](54-ui-admin.md).

Dùng chung một nguồn trạng thái Graph Release và một hàng đợi phản hồi cho LEGAL_OFFICER và ADMIN theo quyền. Cùng đề xuất tổ chức với 54. FR-LO-06 vẫn Could-have.

### Phạm vi UI đã duyệt

| Nhóm | Màn hình và tương tác | Tích hợp sau UI |
|---|---|---|
| Tổng quan pháp chế | Số văn bản, bản đang hoạt động, cảnh báo, số phản hồi chờ khớp danh sách mẫu. Mở đúng mục từ số liệu. Phân biệt chưa có release, dữ liệu trống, đang tải và lỗi. | 37 lấy số liệu và điều hướng vào hàng đợi. |
| Quản lý văn bản và tiếp nhận · J4 | Lọc, mở, xem trước khai báo mới, sửa metadata, hủy, xem lịch sử và lý do xóa mềm. Chọn từ tệp minh họa có sẵn. Xem trạng thái chờ bàn giao, có kết quả hoặc lỗi. Không mở tệp thật, không chốt trường metadata, bước chuẩn bị dữ liệu B-06 vẫn TBD. | 33 khai báo và lịch sử. 40 nhận tệp khi đủ đầu vào. 41 kiểm J4 thật. |
| Phiên bản, hiệu lực và quan hệ | Dòng thời gian, điều khoản, chuyển tiếp, thay đổi chưa phát hành so với bản đang phục vụ. Xem hai chiều, nguồn, đích, loại tác động, ngày và căn cứ. Nhập thử rồi hủy. Phân biệt thiếu đích, chưa xác minh và đã xác minh. | 33 ghi tác động. 08 dựng quan hệ. 34 nối chi tiết đã đối chiếu. |
| Đối chiếu và xác minh | Từ cảnh báo mở đúng đoạn nguồn minh họa. Kiểm trường hợp thiếu tệp hoặc nguyên văn lệch. Nhận và xem xét cùng đề xuất cơ cấu từ 54, xem trước chấp nhận có căn cứ hoặc bác có lý do. Xác minh một mục không tự duyệt cả bản. | 34 xác minh từng mục. 36 theo dõi kết quả cơ cấu. 09 giữ bước duyệt release. |
| Graph Release · J6 | 53 sở hữu duy nhất danh sách, bộ lọc, chi tiết, thao tác chạy Builder mẫu, trạng thái và lỗi dựng, báo cáo, so sánh và duyệt Verified → Approved. Nêu lý do chưa thể duyệt. Không chạy job thật. LEGAL_OFFICER không có lệnh kích hoạt hoặc rollback. | 06–10 giữ nghiệp vụ. 35 tích hợp J6 theo [phân công đã duyệt](../reviews/ticket-ownership-audit.md#graph-release-web). |
| Phản hồi · J5 | Một danh sách chung có bộ lọc, chi tiết, phân loại và trạng thái xử lý. Chỉ hiện câu hỏi gốc, câu viết lại, câu trả lời, căn cứ, `release_id` và ghi chú của lượt được chia sẻ. Thử phân loại lỗi dữ liệu, lỗi truy xuất, lỗi diễn giải hoặc ngoài phạm vi. Xem mẫu chuyển đầu mối, người xử lý, ghi chú, lịch sử xử lý, hủy và đối chiếu số chờ. Không mở được lượt khác, memory hay toàn hội thoại. | 28 giới hạn dữ liệu chia sẻ. 37 nối nghiệp vụ và lưu lịch sử. 47 kiểm quyền theo [quyết định J5](../reviews/ticket-ownership-audit.md#tich-hop-j5). |

### Hai mức nghiệm thu

**UI Acceptance.** Kiểm từng nhóm trên trình duyệt với fixture cô lập có nhãn, tách hồi quy 01–02. Ghi vai trò, kênh, kích thước, responsive, trạng thái, tương tác, điều hướng, bàn phím, focus và nhãn hỗ trợ. Kiểm mạng và bản build mặc định. Không ghi thật từ mẫu, không báo thành công giả, không xây Backend, API, DB, Builder hoặc chạy model thật cho fixture.

**Functional Acceptance.** Ticket chức năng nối API và cơ sở dữ liệu thật, kiểm quyền, nghiệp vụ, AI/KG khi áp dụng, lỗi, đọc lại và liên thông qua các seam gốc. Ghi bằng chứng riêng theo [quy ước](../README.md#acceptance). UI đạt không đóng phần chức năng.

## Tiêu chí nghiệm thu

- [ ] Tổng quan hiện số văn bản, release đang hoạt động, cảnh báo và số phản hồi chờ khớp với danh sách mẫu. Chọn cảnh báo hoặc số phản hồi mở đúng mục. Phân biệt chưa có release, đang tải, danh sách trống và lỗi.
- [ ] Lọc và mở đúng văn bản. Xem cấu trúc điều khoản, phiên bản và chuyển tiếp. Sửa thử số hiệu, trích yếu, cơ quan hoặc các ngày rồi hủy để trở về giá trị mẫu. Phân biệt bản “đã sửa, chưa phát hành” với bản đang phục vụ.
- [ ] Xem căn cứ, dẫn chiếu, sửa đổi, thay thế và bãi bỏ theo chiều vào và ra. Thấy nguồn, đích, ngày áp dụng và cảnh báo khi thiếu đích hoặc chưa xác minh. Từ lỗi mở được đoạn đối chiếu mẫu, thiếu nguồn thì báo rõ.
- [ ] Mở đề xuất chờ xác minh, nhập thử căn cứ hoặc lý do bác bỏ rồi hủy. Xem báo cáo kiểm tra và chênh lệch giữa hai release. Chỉ bản `Verified` cho xem trước bước xác nhận nội dung sang `Approved`. Bản lỗi nêu lý do bị chặn. Không đổi trạng thái hoặc báo đã duyệt.
- [ ] Chỉ hiển thị câu hỏi gốc, câu viết lại, câu trả lời, căn cứ, `release_id` và ghi chú của lượt được gửi. Chọn thử nhóm lỗi dữ liệu, truy xuất, diễn giải hoặc ngoài phạm vi và nhập ghi chú cục bộ. Không mở được lượt khác, toàn hội thoại hay bộ nhớ.
- [ ] USER không thấy khu vực pháp chế. LEGAL_OFFICER và ADMIN cùng xem được nghiệp vụ trên. LEGAL_OFFICER không thấy kích hoạt, rollback, quản lý tài khoản hoặc cấu hình model.

## Seam kiểm thử

Kiểm bổ trợ trên trình duyệt với ba vai trò. Đi từ dashboard qua hai phiên bản văn bản, một quan hệ chưa rõ, báo cáo lỗi và bản `Verified`. Mở phản hồi mẫu chỉ chứa một lượt. Đối chiếu giao diện sau khi hủy và tải lại, kiểm tra không có yêu cầu ghi. Nghiệm thu API và Builder vẫn qua Seam 1 và 2 ở ticket chức năng.

## Ngoài phạm vi

Không upload, đọc tệp thật, sửa registry, chạy Builder, xác minh, phê duyệt hoặc lưu phản hồi thật (08–09, 28, 33–35, 37, 40–41). B-06 vẫn TBD. Giao diện kích hoạt và rollback thuộc [54](54-ui-admin.md). Quyền xem audit văn bản của LEGAL_OFFICER vẫn PROPOSED.

## Comments
