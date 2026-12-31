# Quản lý tri thức và Knowledge Graph

Từ mỗi trích dẫn, người đọc cần tìm được đúng đoạn trong tệp gốc và phiên bản áp dụng vào ngày xét. Người quản lý cần tra được ai đã duyệt nội dung và bản phát hành nào đã cung cấp câu trả lời.

## Hiện có

Sau khi đồng ý xử lý dữ liệu, `LEGAL_OFFICER` hoặc `ADMIN` có thể gửi `{"snapshot_id":"<UUID>"}` của bản đã đăng ký đến [API phát hành](../src/ctu_assistant/backend/releases.py) qua `POST /api/v1/releases/jobs`. Lấy `job_id` từ phản hồi `202` để theo dõi bằng `GET /api/v1/releases/jobs/{job_id}`. Khi bản dựng đạt `Verified`, dùng `staging.release_id` cho các thao tác duyệt và đổi bản.

[Bộ tiếp nhận](../src/ctu_assistant/builder/intake.py) kiểm tra dữ liệu, loại bản ghi không có `distribution=all` và báo lỗi theo bản ghi. [Kho tệp](../src/ctu_assistant/files.py) đọc theo SHA-256 và kiểm lại nội dung.

[Ví dụ đã chạy](../examples/bo-luat-lao-dong.json) trích Điều 106 và 110 từ [Bộ luật Lao động 45/2019/QH14](https://vanban.chinhphu.vn/?docid=198540&lang=vi&pageid=27160). Đối chiếu [bản ký](https://datafiles.chinhphu.vn/cpp/files/vbpq/2019/12/45.signed.pdf) và [Điều 15 Luật Sở hữu trí tuệ](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/12/184-vbhn-vpqh.signed.pdf#page=14) khi kiểm quyền khai thác văn bản pháp luật. Không suy rộng quyền này cho tài liệu nội bộ hay phần chú giải của bên khác.

Đường nhập `manual-v1` dành cho người vận hành tin cậy. Người nhập đối chiếu thủ công nguồn, quyền và nội dung trước khi xác nhận `approved=true`. Bộ nạp chặn bản chưa duyệt, thiếu `distribution=all`, quan hệ chưa xác minh và công việc chờ xử lý. [Builder](../src/ctu_assistant/builder/plan.py) kiểm khoảng byte UTF-8 trên bản trích. Với dữ liệu CLI chỉ có bản trích, số trang trong Web là trang của bản trích.

## Từ tệp gốc đến nội dung đã duyệt

Trên Web chạy với `-AI`, mở **Quản trị → Quản lý tài liệu** trên máy tính. LEGAL_OFFICER hoặc ADMIN tải PDF có chữ (tối đa 10 MB, 100 trang, 300.000 ký tự). Không nhận trang xoay, trang thiếu chữ hoặc tệp khóa. [Bộ trích](../src/ctu_assistant/pdf.py) nhận biết nhãn chương, điều, khoản, điểm theo dòng. Mục kéo dài qua trang được tách tại ranh giới trang. Kiểm tra thứ tự đọc, nhất là khi có bảng, cột hoặc tiêu đề lặp.

- Mở tài liệu và chọn từng mục để đối chiếu vùng đánh dấu. Sửa nội dung, nhãn và metadata, chọn mục nguồn và văn bản đích cho căn cứ, dẫn chiếu, thay thế toàn văn từ ngày có hiệu lực hoặc ban hành kèm theo (hai tệp có ngày hiệu lực riêng). Có thể lưu nháp hoặc xác nhận quyền phổ biến và chọn **Duyệt và chuẩn bị cập nhật**. Hệ thống tự lưu trước khi duyệt. Sửa sau duyệt tạo nháp mới, không thay đổi bản cũ. Sửa đổi một phần chỉ lưu nháp, chưa tự hợp nhất điều khoản. Người duyệt chịu trách nhiệm nhận diện các tác động còn thiếu.
- [Kho biên tập](../src/ctu_assistant/backend/knowledge.py) lưu nội dung mỗi bản theo `Content`, gồm metadata, danh sách mục theo trang và liên kết. Vùng nguồn gắn cố định theo thứ tự mục trong PDF. PostgreSQL giữ tác giả, thời điểm, phê duyệt và bản ghi Builder. Mỗi snapshot ghim các revision đã duyệt. Giữ cả volume `sources` và PostgreSQL khi sao lưu.
- Hệ thống tự chuẩn bị từ bản đã duyệt gần nhất của từng tài liệu, kể cả khi có nháp mới. Nội dung nhập thủ công đang phục vụ vẫn được giữ. Ở **Cập nhật và khôi phục**, kiểm tra thay đổi. Người duyệt có thể xác nhận trước. ADMIN chọn **Áp dụng cập nhật** để xác nhận và chuyển bản. Nếu chuẩn bị trên đích giữ bản trước, phải xác nhận mất khả năng khôi phục nhanh. Có thể dựng lại snapshot đã lưu và duyệt lại. Qua CLI, thêm `--replace-backup RELEASE_ID` cho lệnh build khi cần xác nhận.
- Khi người dùng yêu cầu trích nguyên văn, hệ thống kiểm hash PDF và lấy chữ đã trích lúc tải lên theo đúng trang, vị trí mục và bản phát hành của lượt hỏi. Nếu nội dung đã duyệt khác, câu trả lời hiển thị nguyên văn PDF trước, rồi đến bản trích đã duyệt. Nếu không đối chiếu được PDF hoặc nguồn chỉ có bản trích từ CLI, hệ thống chỉ ghi nhãn bản trích đã duyệt.
- Khi mở nguồn trong hội thoại cũ, hệ thống kiểm chủ sở hữu, lượt, trích dẫn, bản trích và tọa độ trước khi trả ảnh vùng gốc theo bản phát hành ban đầu. Không phục vụ PDF thô.

## Mô hình phục vụ truy vấn

Graph mới có 15 nhãn và 26 loại cạnh. Thông tin biểu mẫu giữ trong dữ liệu đã duyệt, không tạo đỉnh và cạnh riêng. Điều kiện nằm trong nguyên văn của phiên bản, không sinh `ApplicabilityCondition` hay `HAS_CONDITION`. Dùng `LegalEffect` thay cho các cạnh suy ra giữa hai văn bản. Quan hệ chưa phân loại chỉ ở hàng chờ. Đường đọc vẫn hiểu graph cũ.

Phân biệt **bản biên tập** do con người sửa, **phiên bản pháp lý** ứng với một khoảng hiệu lực và **Graph Release** là một lần phát hành dữ liệu. Sửa lỗi OCR không tự tạo hiệu lực mới. Một bản phát hành có thể chứa nhiều phiên bản của cùng điều khoản.

| Cần tra | Biểu diễn ưu tiên |
| --- | --- |
| Văn bản và đơn vị ban hành | `LegalDocument` liên kết `Organization` qua `ISSUED_BY`. Quyết định và quy chế ban hành kèm có ID riêng, nối bằng `PROMULGATES` dù dùng chung tệp. Không tự đặt số hay suy ra hiệu lực cho quy chế khi thiếu căn cứ. |
| Điều, khoản, điểm | Dùng `HAS_UNIT` và `HAS_CHILD` cho cấu trúc. `LegalUnit` có ID ổn định, nối từng `LegalUnitVersion` bằng `HAS_VERSION`. Đổi số, tách hay nhập điều cần ánh xạ đã xác nhận. |
| Nguồn | Từ phiên bản theo `SOURCED_FROM` đến `SourceFragment`, rồi `IN_FILE` tới `SourceFile`. Giữ nguyên văn, mã tệp, hash, vị trí và phương pháp trích. Một nhận định có thể cần nhiều đoạn. |
| Dẫn chiếu và thay đổi | `CITES` và `BASED_ON` chỉ đường đến căn cứ. `LegalEffect` ghi tác động, nguồn gây ra, đích và phiên bản bắt đầu hoặc kết thúc. Phân biệt sửa, bổ sung, thay thế, bãi bỏ, hết hạn, tạm ngưng, tiếp tục và đính chính. |
| Đối tượng, đơn vị và thủ tục | Giữ điều kiện và ngoại lệ nguyên văn. Chỉ thêm `Subject`, liên kết áp dụng, phân công, ủy quyền, bước khi cần truy vấn. |

Ví dụ, nếu văn bản B sửa khoản 2 của A từ ngày D, giữ bản cũ và nối bản mới với đoạn sửa trong B. Khi hỏi về hồ sơ nộp trước D, cần đọc cả điều khoản chuyển tiếp. Phân biệt ngày nộp, ngày xét, ngày hiệu lực và ngày hệ thống đổi bản. Nếu mốc kết thúc hoặc phạm vi còn mơ hồ, giữ trạng thái chưa xác định và kiểm các ngày trước, đúng và sau mốc.

## Dựng và phát hành an toàn

1. [Worker](../src/ctu_assistant/worker.py) có ba hàm cần gọi theo thứ tự. `run_once` nhận việc và kiểm snapshot. `stage` lập kế hoạch và ghi vào vùng dựng cách ly (staging). [GraphPlan](../src/ctu_assistant/builder/graph_plan.py) mô tả node, cạnh và hash. Chỉ dùng lại vector khi nội dung và cấu hình embedding khớp.
2. Giữ hai đích `neo4j-blue` và `neo4j-green` cho đến khi kiểm chứng được cách thay thế an toàn. [Writer](../src/ctu_assistant/builder/writer.py) xóa dữ liệu đích trước khi dựng lại, nên phải khóa và kiểm danh tính đích rảnh. Không ghi vào bản đang phục vụ, còn lượt đọc, đang chờ làm rõ hoặc chưa hủy xong.
3. `verify_release` đọc lại dữ liệu, kiểm cấu trúc, nguồn, vector, chỉ mục và hash. `Verified` chỉ xác nhận kỹ thuật. Kiểm phiên bản luôn bắt buộc. Kiểm không có đối tượng phù hợp mang trạng thái `not_applicable`. Thiếu truy vấn hoặc không chứng minh được kết quả bắt buộc là `failed`. Registry chặn duyệt và chuyển bản nếu thiếu phép kiểm, còn `unchecked` hoặc có lỗi. [Báo cáo chênh lệch](../src/ctu_assistant/builder/verify.py) so sánh cả giá trị băm của node và cạnh cùng ID, các mục thêm và mất. Web đối chiếu nội dung hai bản theo snapshot.
4. `LEGAL_OFFICER` hoặc `ADMIN` duyệt bản đã kiểm (`Approved`). Chỉ `ADMIN` được kích hoạt (`Active`) hoặc rollback. Hai bước có thể do cùng một ADMIN thực hiện và được ghi riêng. API đối chiếu ID đích và hash, rồi registry đổi con trỏ trong giao dịch. Lỗi dựng không được làm mất bản đang phục vụ.
5. Khi cần **rollback**, kiểm bản cũ còn đúng đích và hash trước khi chuyển lại. Nếu đích đã được cấp lại, phải dựng, kiểm và duyệt lại từ snapshot lưu. Giữ nguồn để đối chiếu lịch sử kể cả sau khi tái dùng đích. Hai đích không bảo đảm luôn có một bản dự phòng dùng ngay.

Xem [cấu hình và phục hồi](OPERATIONS.md) trước khi vận hành. Các bước trên hiện cần môi trường đã cấp đủ kết nối và bộ đọc snapshot.
