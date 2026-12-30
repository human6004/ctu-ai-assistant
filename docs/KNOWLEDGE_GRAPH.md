# Quản lý tri thức và Knowledge Graph

Từ mỗi trích dẫn, người đọc cần tìm được đúng đoạn trong tệp gốc và phiên bản áp dụng vào ngày xét. Người quản lý cần tra được ai đã duyệt nội dung và bản phát hành nào đã cung cấp câu trả lời.

## Hiện có

Sau khi đồng ý xử lý dữ liệu, `LEGAL_OFFICER` hoặc `ADMIN` có thể gửi `{"snapshot_id":"<UUID>"}` của bản đã đăng ký đến [API phát hành](../src/ctu_assistant/backend/releases.py) qua `POST /api/v1/releases/jobs`. Lấy `job_id` từ phản hồi `202` để theo dõi bằng `GET /api/v1/releases/jobs/{job_id}`. Khi bản dựng đạt `Verified`, dùng `staging.release_id` cho các thao tác duyệt và đổi bản.

[Bộ tiếp nhận](../src/ctu_assistant/builder/intake.py) kiểm tra dữ liệu, loại bản ghi không có `distribution=all` và báo lỗi theo bản ghi. [Kho tệp](../src/ctu_assistant/files.py) đọc theo SHA-256 và kiểm lại nội dung.

[Ví dụ đã chạy](../examples/bo-luat-lao-dong.json) trích Điều 106 và 110 từ [Bộ luật Lao động 45/2019/QH14](https://vanban.chinhphu.vn/?docid=198540&lang=vi&pageid=27160). Đối chiếu [bản ký](https://datafiles.chinhphu.vn/cpp/files/vbpq/2019/12/45.signed.pdf) và [Điều 15 Luật Sở hữu trí tuệ](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/12/184-vbhn-vpqh.signed.pdf#page=14) khi kiểm quyền khai thác văn bản pháp luật. Không suy rộng quyền này cho tài liệu nội bộ hay phần chú giải của bên khác.

Đường nhập `manual-v1` dành cho người vận hành tin cậy. Người nhập đối chiếu thủ công nguồn, quyền và nội dung trước khi xác nhận `approved=true`. Bộ nạp chặn bản chưa duyệt, thiếu `distribution=all`, quan hệ chưa xác minh và công việc chờ xử lý. [Builder](../src/ctu_assistant/builder/plan.py) kiểm khoảng byte UTF-8 trên bản trích. Số trang trong Web thuộc bản trích, chưa định vị trên PDF gốc.

## Từ tệp gốc đến nội dung đã duyệt

Đây là luồng cần xây dựng trong ứng dụng. PostgreSQL sẽ giữ lịch sử biên tập, nội dung đã duyệt, các quan hệ có căn cứ và quyết định duyệt. Tệp gốc cùng các bản trích bất biến nằm trong kho tệp. [Caddy hiện giới hạn](../deploy/Caddyfile) phần thân yêu cầu API ở `16KB`. Khi bổ sung tải tệp, cần đặt giới hạn riêng cho đường nhận tệp.

1. **Tiếp nhận.** Thầy cô hoặc người được phân công tải PDF, Word hoặc ảnh. Kiểm riêng quyền nộp và quyền phổ biến. Cách ly tệp, kiểm loại thực, dung lượng, số trang và giới hạn giải nén. Xử lý trong môi trường hạn quyền, không chạy macro hay nạp liên kết ngoài.
2. **Trích xuất.** Dùng lớp chữ PDF khi đọc được. Dùng OCR tự vận hành hoặc API OCR bên ngoài khi được phép gửi phần dữ liệu đó. Không tự chuyển dịch vụ. Với Word, giữ đoạn, bảng, hàng, ô và đơn vị tính. Muốn định vị theo trang cần bản kết xuất cố định.
3. **Đối chiếu.** Hiển thị bản trích cạnh bản gốc, đánh dấu phần chưa chắc. Lưu riêng tọa độ trang hoặc ô trên bản gốc và khoảng ký tự hay byte trên bản trích. Mỗi lần sửa tạo bản biên tập mới có mã, hash, tác giả và thời gian. Kiểm phiên bản lúc lưu để tránh ghi đè.
4. **Duyệt.** Xác nhận nội dung và từng quan hệ dựa trên đoạn chứng minh, chiều liên kết, văn bản hoặc điều khoản đích, phạm vi và thời điểm. Cho phép sửa đích, bác bỏ hoặc để chờ. Khi nguồn đổi, duyệt lại phần bị ảnh hưởng. Quan hệ còn nghi vấn có thể đổi nghĩa hoặc hiệu lực phải chặn phát hành phần liên quan.
5. **Chốt snapshot.** Chọn đúng các bản biên tập đã duyệt kèm hash cho một lần dựng. Chỉ phổ biến nội dung được phép cho mọi người dùng đã đăng nhập. Giữ bản nháp, quan hệ chưa duyệt, tài liệu hạn chế hoặc chưa rõ quyền và dữ liệu cá nhân ngoài đồ thị phục vụ, chỉ mục và API đọc nguồn.

## Mô hình phục vụ truy vấn

Phân biệt **bản biên tập** do con người sửa, **phiên bản pháp lý** ứng với một khoảng hiệu lực và **Graph Release** là một lần phát hành dữ liệu. Sửa lỗi OCR không tự tạo hiệu lực mới. Một bản phát hành có thể chứa nhiều phiên bản của cùng điều khoản.

| Cần tra | Biểu diễn ưu tiên |
| --- | --- |
| Văn bản và đơn vị ban hành | `LegalDocument` liên kết `Organization` qua `ISSUED_BY`. Quyết định và quy chế ban hành kèm có ID riêng, nối bằng `PROMULGATES` dù dùng chung tệp. Không tự đặt số hay suy ra hiệu lực cho quy chế khi thiếu căn cứ. |
| Điều, khoản, điểm | Dùng `HAS_UNIT` và `HAS_CHILD` cho cấu trúc. `LegalUnit` có ID ổn định, nối từng `LegalUnitVersion` bằng `HAS_VERSION`. Đổi số, tách hay nhập điều cần ánh xạ đã xác nhận. |
| Nguồn | Từ phiên bản theo `SOURCED_FROM` đến `SourceFragment`, rồi `IN_FILE` tới `SourceFile`. Giữ nguyên văn, mã tệp, hash, vị trí và phương pháp trích. Một nhận định có thể cần nhiều đoạn. |
| Dẫn chiếu và thay đổi | `CITES` và `BASED_ON` chỉ đường đến căn cứ. `LegalEffect` ghi tác động, nguồn gây ra, đích và phiên bản bắt đầu hoặc kết thúc. Phân biệt sửa, bổ sung, thay thế, bãi bỏ, hết hạn, tạm ngưng, tiếp tục và đính chính. |
| Đối tượng, đơn vị và thủ tục | Giữ điều kiện và ngoại lệ nguyên văn. Chỉ thêm `Subject`, liên kết áp dụng, phân công, ủy quyền, bước và biểu mẫu khi cần truy vấn. Phân biệt mẫu được nhắc tới với mẫu bắt buộc. |

Ví dụ, nếu văn bản B sửa khoản 2 của A từ ngày D, giữ bản cũ và nối bản mới với đoạn sửa trong B. Khi hỏi về hồ sơ nộp trước D, cần đọc cả điều khoản chuyển tiếp. Phân biệt ngày nộp, ngày xét, ngày hiệu lực và ngày hệ thống đổi bản. Nếu mốc kết thúc hoặc phạm vi còn mơ hồ, giữ trạng thái chưa xác định và kiểm các ngày trước, đúng và sau mốc.

## Dựng và phát hành an toàn

1. [Worker](../src/ctu_assistant/worker.py) có ba hàm cần gọi theo thứ tự. `run_once` nhận việc và kiểm snapshot. `stage` lập kế hoạch và ghi vào vùng dựng cách ly (staging). [GraphPlan](../src/ctu_assistant/builder/graph_plan.py) mô tả node, cạnh và hash. Chỉ dùng lại vector khi nội dung và cấu hình embedding khớp.
2. Giữ hai đích `neo4j-blue` và `neo4j-green` cho đến khi kiểm chứng được cách thay thế an toàn. [Writer](../src/ctu_assistant/builder/writer.py) xóa dữ liệu đích trước khi dựng lại, nên phải khóa và kiểm danh tính đích rảnh. Không ghi vào bản đang phục vụ, còn lượt đọc, đang chờ làm rõ hoặc chưa hủy xong.
3. `verify_release` đọc lại dữ liệu, kiểm cấu trúc, nguồn, vector, chỉ mục và hash. `Verified` chỉ xác nhận kỹ thuật. Kiểm phiên bản luôn bắt buộc. Kiểm không có đối tượng phù hợp mang trạng thái `not_applicable`. Thiếu truy vấn hoặc không chứng minh được kết quả bắt buộc là `failed`. Registry chặn duyệt và chuyển bản nếu thiếu phép kiểm, còn `unchecked` hoặc có lỗi. [Báo cáo chênh lệch](../src/ctu_assistant/builder/verify.py) hiện liệt kê ID mới của văn bản, phiên bản, tác động và các cạnh mất. So sánh chi tiết khi ID giữ nguyên còn thuộc Cụm 3.
4. `LEGAL_OFFICER` hoặc `ADMIN` duyệt bản đã kiểm (`Approved`). Chỉ `ADMIN` được kích hoạt (`Active`) hoặc rollback. Hai bước có thể do cùng một ADMIN thực hiện và được ghi riêng. API đối chiếu ID đích và hash, rồi registry đổi con trỏ trong giao dịch. Lỗi dựng không được làm mất bản đang phục vụ.
5. Khi cần **rollback**, kiểm bản cũ còn đúng đích và hash trước khi chuyển lại. Nếu đích đã được cấp lại, phải dựng, kiểm và duyệt lại từ snapshot lưu. Giữ nguồn để đối chiếu lịch sử kể cả sau khi tái dùng đích. Hai đích không bảo đảm luôn có một bản dự phòng dùng ngay.

Xem [cấu hình và phục hồi](OPERATIONS.md) trước khi vận hành. Các bước trên hiện cần môi trường đã cấp đủ kết nối và bộ đọc snapshot.
