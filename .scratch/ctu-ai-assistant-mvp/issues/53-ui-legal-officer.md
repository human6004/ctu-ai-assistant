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
