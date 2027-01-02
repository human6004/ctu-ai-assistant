# Quản lý tri thức và Knowledge Graph

Từ mỗi trích dẫn, người đọc cần tìm được đúng đoạn trong tệp gốc và phiên bản áp dụng vào ngày xét. Người quản lý cần tra được ai đã duyệt nội dung và bản phát hành nào đã cung cấp câu trả lời.

## Hiện có

Sau khi đồng ý xử lý dữ liệu, `LEGAL_OFFICER` hoặc `ADMIN` có thể gửi `{"snapshot_id":"<UUID>"}` của bản đã đăng ký đến [API phát hành](../src/ctu_assistant/backend/releases.py) qua `POST /api/v1/releases/jobs`. Lấy `job_id` từ phản hồi `202` để theo dõi bằng `GET /api/v1/releases/jobs/{job_id}`. Khi bản dựng đạt `Verified`, dùng `staging.release_id` cho các thao tác duyệt và đổi bản.

[Bộ tiếp nhận](../src/ctu_assistant/builder/intake.py) kiểm tra dữ liệu, loại bản ghi không có `distribution=all` và báo lỗi theo bản ghi. [Kho tệp](../src/ctu_assistant/files.py) đọc theo SHA-256 và kiểm lại nội dung.

[Ví dụ đã chạy](../examples/bo-luat-lao-dong.json) trích Điều 106 và 110 từ [Bộ luật Lao động 45/2019/QH14](https://vanban.chinhphu.vn/?docid=198540&lang=vi&pageid=27160). Đối chiếu [bản ký](https://datafiles.chinhphu.vn/cpp/files/vbpq/2019/12/45.signed.pdf) và [Điều 15 Luật Sở hữu trí tuệ](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/12/184-vbhn-vpqh.signed.pdf#page=14) khi kiểm quyền khai thác văn bản pháp luật. Không suy rộng quyền này cho tài liệu nội bộ hay phần chú giải của bên khác.

Đường nhập `manual-v1` dành cho người vận hành tin cậy. Người nhập đối chiếu thủ công nguồn, quyền và nội dung trước khi xác nhận `approved=true`. Bộ nạp chặn bản chưa duyệt, thiếu `distribution=all`, quan hệ chưa xác minh và công việc chờ xử lý. [Builder](../src/ctu_assistant/builder/plan.py) kiểm khoảng byte UTF-8 trên bản trích. Với dữ liệu CLI chỉ có bản trích, số trang trong Web là trang của bản trích.

## Đơn vị và hồ sơ

Trong **Tài liệu**, ADMIN tạo và sửa cây đơn vị. Mở menu ⋮ → **Chỉnh sửa và xác minh**, kiểm tra tên, tên cũ và đơn vị cha rồi đánh dấu **Đã xác minh tên và cơ cấu**. Khi dùng đơn vị làm căn cứ trong bản trích, cần xác minh cả cấp trên. Giữ mã khi đổi tên hoặc chuyển cấp. Khi sáp nhập, ngừng đơn vị cũ và chọn đơn vị kế thừa. Tên cũ vẫn tìm được. Chọn một đơn vị để lọc theo nơi ban hành, nơi áp dụng hoặc nơi phụ trách. Cây mô tả tổ chức, không truyền phạm vi hay quyền truy cập xuống cấp dưới.

Mũi tên chỉ mở một cấp. Bấm tên để xem tài liệu quản lý, dùng **Bộ lọc** để đổi sang phạm vi áp dụng hoặc nơi ban hành. Nhóm hiển thị chỉ gom các đơn vị cùng cha. Số cạnh tên đếm hồ sơ đang dùng do đơn vị quản lý. Khi cần xem đơn vị cũ, bật **Hiện đơn vị đã dừng**.

Chọn **Thêm tài liệu** để tải nhiều tệp hoặc tạo hồ sơ. Đơn vị quản lý mặc định theo mục đang chọn. Chọn kiểm tra Markdown trước hoặc phân tích tự động. Hủy tại hàng đợi sẽ bỏ kết quả đang xử lý và giữ hồ sơ, các bản đã lưu. Đánh dấu tối đa 300 hàng để chuyển đơn vị quản lý cùng lúc. Phạm vi áp dụng giữ nguyên. Nếu hồ sơ đã đổi hoặc bị xóa, màn hình liệt kê riêng các mục đã chuyển và chưa chuyển. Dùng menu ⋮ để thay tệp, chuyển quản lý, xem lịch sử hoặc xóa nháp. Xóa cần xác nhận, không áp dụng cho tài liệu đã vào bản dựng hoặc còn được dẫn chiếu. Bản trích JSON vẫn nhập và xuất cùng nguồn.

ADMIN và LEGAL_OFFICER có thể **Tạo hồ sơ** trước khi có tệp, lưu nhiều URL, hẹn ngày rà soát và thêm liên kết chờ theo số hiệu. Mở lại để tìm đích theo tên, mã, cơ quan, ngày, loại và kiểm tra bằng chứng. Xem **Ảnh hưởng** tại văn bản đích, **Rà soát tác động** tại văn bản sửa đổi. Danh sách gồm cả gợi ý chưa xác nhận, không tự đổi hiệu lực. **Bổ sung tệp gốc** hoặc **Cập nhật bản gốc** tạo bản biên tập. Lịch sử giữ tệp tương ứng với từng phiên bản.

Trong bản trích, mở **Phạm vi và đối tượng**, chọn mục làm căn cứ rồi kiểm tra đơn vị, nhóm nghề nghiệp và loại hồ sơ. Áp dụng chung cho các mục đã duyệt trong bản này, không bắt buộc chủ đề. ADMIN kiểm tra cơ cấu trước khi duyệt. Thay đổi hồ sơ không ghi đè bản trích. Khi tên hoặc cấp thay đổi, đối chiếu và duyệt lại các bản trích liên quan trước khi dựng chung. Liên kết hồ sơ chỉ chuyển sang bản trích sau khi người biên tập chọn loại phù hợp, kiểm tra đích đã duyệt và xác nhận. Giữ nguyên điều kiện và ngoại lệ trong nội dung.

**Ngừng sử dụng** loại hồ sơ khỏi lần dựng thông thường kế tiếp. Rà soát liên kết tới hồ sơ đó và giữ ít nhất một văn bản đã duyệt trong kho phát hành. Việc này khác với ghi nhận ngày hết hiệu lực hoặc bãi bỏ theo văn bản. Chỉ ADMIN chuyển bản phục vụ hoặc khôi phục. Khi khôi phục cả bản phát hành, kiểm tra lại phạm vi của snapshot cũ.

## Từ tệp gốc đến nội dung đã duyệt

Trên Web máy tính chạy với `-AI`, LEGAL_OFFICER hoặc ADMIN vào **Quản trị → Quản lý tri thức**. Chọn nhiều tệp một lần. Mỗi bản gốc tối đa 20 MB (20.000.000 byte), 100 trang và 300.000 ký tự trích xuất. Gói JSON tối đa 32 MB, gồm bản gốc mã hóa Base64 và nội dung đối chiếu. Tệp Markdown đính kèm tối đa 1,6 MB và 400.000 ký tự. Hệ thống nhận từng tệp độc lập, bỏ tệp trùng theo nội dung. Có thể rời trang, quay lại xem trạng thái và thử lại từng lỗi. Sửa bản trích đã có bằng cách mở tài liệu đó.

- **PDF, ảnh và Word.** PDF ưu tiên lớp chữ. Tesseract đọc trang scan, trang xoay hoặc cắt khung và ảnh JPEG/PNG. Trên trang có lớp chữ, chỉ nhận dạng thêm vùng ảnh chiếm ít nhất 12% trang và không chứa tâm dòng chữ đã trích. Kiểm số, dấu và cột trong bảng. DOCX đọc đoạn và hàng bảng trong phần thân rồi dàn trang để đối chiếu. Trang này có thể khác bản in. Với biểu đồ, ảnh nhúng, bố cục phức tạp hoặc DOC cũ, hãy xuất PDF trước.
- **Markdown.** Chọn **Kiểm tra Markdown trước** hoặc **Tự động phân tích bằng AI** khi tải. Để bỏ qua OCR, chọn cùng lúc bản gốc và một tệp UTF-8 cùng tên, chẳng hạn `qd.pdf` và `qd.md`. Phân trang bằng `<!-- page -->`, số trang phải khớp. Markdown bên ngoài chỉ định vị đến trang. Tệp **Tải Markdown** dùng cùng quy ước.
- **Đối chiếu.** Chọn trang, đặt con trỏ vào đoạn cần xem và so với vùng tô sáng. Ngăn các đoạn bằng dòng trống. Khi tách, gộp hoặc đổi thứ tự làm mất liên kết, kiểm tra cả trang. Có thể xem trước, lưu nháp rồi phân tích lại mà không nhận dạng chữ lần nữa. Sửa Markdown tạo nháp cần phân tích lại, bỏ các xác nhận cũ và chặn phát hành nhầm bản chờ. Lịch sử vẫn giữ bản đã duyệt.
- **Chuẩn hóa.** Worker gửi từng nhóm khối cùng trang dưới dạng cặp mã và nội dung. [Schema đề xuất](../src/ctu_assistant/ingestion.py) dùng chung trường thông tin và loại quan hệ với bản trích. LLM đề xuất ngày, nơi bắt đầu mục và liên kết theo mã khối. Python kiểm tra tham chiếu, ghép nguyên văn không kèm dấu định dạng với vùng nguồn. Khi tắt model, lỗi kết nối hoặc sai schema, vẫn có thể sửa và duyệt thủ công. Không suy ra hiệu lực từ ngày ký.
- **Bản trích bên ngoài.** Chọn **Xuất bản trích kèm tệp gốc** trên một bản đã lưu để xem mẫu. Tệp JSON UTF-8 theo [Package và Content](../src/ctu_assistant/ingestion.py) gồm `source` (Base64 của tệp gốc), `sha256` (hex), `content` và `boxes`. Mỗi mục trong `content.units` có `location`, `page` từ 1 và `text`, đi cùng một vùng `[trái, trên, phải, dưới]` từ 0 đến 1 tính từ góc trên trái. Sắp theo trang. Ngày dùng `YYYY-MM-DD` hoặc `null`. Chọn gói tối đa 32 MB cùng các tệp khác. Hệ thống kiểm nguồn và trang, bỏ xác nhận cũ, không chạy OCR hay LLM cho gói này. Nếu lượt nhập lỗi, có thể tải lại gói đã sửa cho cùng tệp gốc. Để sửa bên ngoài rồi đưa lại vào cùng kho sau khi nhập thành công, mở tài liệu và chọn **Nhập lại bản trích**. Giữ nguyên tệp gốc, vị trí và thứ tự mục. Hệ thống kiểm phiên bản và lưu nháp mới nếu có thay đổi. Kiểm lại vùng và nội dung. Gói xuất chứa bản gốc nên chỉ lưu ở nơi có quyền truy cập.
- **Duyệt.** Đối chiếu từng mục. Bổ sung số, tên, cơ quan và ngày trước khi duyệt. Tạm giữ mục chưa đủ căn cứ sẽ loại cả mục con và liên kết từ đó khỏi bản trích phát hành. Duyệt văn bản đích trước khi xác nhận liên kết. Dùng **Duyệt và về danh sách** cho từng tài liệu, rồi chuẩn bị một lần từ các bản đã duyệt. Nháp mới không thay thế bản đã duyệt.
- **Ví dụ B sửa Điều 5 của A.** Chọn mục nguồn trong B, chọn A và Điều 5 đã duyệt, đối chiếu nội dung, ngày và phạm vi. Chỉ chọn thay nội dung nếu mục nguồn ghi đầy đủ bản mới. Từ ngày B có hiệu lực, phiên bản mới thuộc Điều 5 của A và mở nguồn B. Bản trước vẫn tra theo ngày. Nếu bản duyệt mới của A thay đổi điều khoản đã đối chiếu, mở B để xác nhận lại trước khi chuẩn bị cập nhật. Nếu B chỉ thay cụm từ, giữ hai căn cứ riêng. Với mục có nhiều khoản, đối chiếu từng khoản cuối. Không tự suy ra cách tách, nhập hoặc đổi số. Thay thế và bãi bỏ toàn văn áp dụng cho cả văn bản đích.

- [Kho biên tập](../src/ctu_assistant/backend/knowledge.py) lưu nội dung mỗi bản theo `Content`, gồm metadata, danh sách mục theo trang và liên kết. Mỗi phiên bản giữ mã khối, ranh giới, phần định dạng khác nguyên văn và vùng của từng mục. Bản cũ dùng vị trí đã lưu trên tài liệu. PostgreSQL giữ tác giả, thời điểm, phê duyệt và bản ghi Builder. Mỗi snapshot ghim các revision đã duyệt. Giữ cả volume `sources` và PostgreSQL khi sao lưu.
- Trong **Cập nhật tri thức**, chọn **Dựng đồ thị** để lấy các bản đã duyệt gần nhất. Nếu Markdown đã sửa sau khi duyệt, cần duyệt lại trước khi đưa vào đợt mới. Nội dung nhập thủ công đang phục vụ vẫn được giữ. Theo dõi các bước kiểm tra, lập kế hoạch, embedding, ghi và kiểm chứng. Số vector mới và tái sử dụng tính theo nội dung khác nhau trong cùng cấu hình. Chọn **Xem đồ thị vừa dựng** để kiểm tra trước khi áp dụng. Người duyệt có thể xác nhận trước. ADMIN chọn **Áp dụng cập nhật** để xác nhận và chuyển bản. Nếu chuẩn bị trên đích giữ bản trước, phải xác nhận mất khả năng khôi phục nhanh. Có thể dựng lại snapshot đã lưu và duyệt lại. Qua CLI, thêm `--replace-backup RELEASE_ID` cho lệnh build khi cần xác nhận.
- Chỉ với PDF trích trực tiếp toàn bộ, khi người dùng yêu cầu nguyên văn, hệ thống kiểm hash PDF và lấy chữ đã trích lúc tải lên theo đúng trang, vị trí mục và bản phát hành của lượt hỏi. Nếu nội dung đã duyệt khác, câu trả lời hiển thị nguyên văn PDF trước, rồi đến bản trích đã duyệt. Với OCR, DOCX, Markdown bên ngoài, JSON, nguồn CLI hoặc khi không đối chiếu được PDF, hệ thống chỉ ghi nhãn bản trích đã duyệt.
- Khi mở nguồn trong hội thoại cũ, hệ thống kiểm chủ sở hữu, lượt, trích dẫn, bản trích và tọa độ trước khi trả ảnh vùng gốc theo bản phát hành ban đầu. Không phục vụ PDF thô.

## Khám phá đồ thị trên Web

Trong **Tài liệu**, mở **Cấu trúc** để xem các mục và bản trích JSON. Từ phiên bản đã dựng, **Xem trên đồ thị** lọc theo văn bản đó. Trong **Đồ thị tri thức**, **Lược đồ** đọc [định nghĩa của Builder](../src/ctu_assistant/graph/schema.py). Một loại nút được định nghĩa có thể chưa xuất hiện trong dữ liệu.

**Dữ liệu Neo4j** cho chọn bản đang dùng hoặc bản đã kiểm chứng còn trên đích dự phòng. Tìm văn bản hoặc điều khoản, lọc rồi chọn nút để xem các liên kết vào và ra. Dùng nút quay lại để trở về nút trước. Liên kết về tài liệu dựa trên bản trích đã ghim theo đợt phát hành, trang và vị trí nguồn. Bản CLI không có phiên bản biên tập có thể chỉ xem được nguồn trong đồ thị.

- **Đơn giản** mở danh sách văn bản. Tìm theo số hiệu, tiêu đề hoặc nguyên văn để tìm cả các mục. Khi một mục có nhiều phiên bản, ưu tiên nguồn đã lọc và nội dung khớp, rồi đến ngày bắt đầu hiệu lực mới nhất. Đây là màn hình đối chiếu, không xét hiệu lực theo ngày như chatbot.
- **Chi tiết** hiện thêm phiên bản, đoạn nguồn và tệp. Hai chế độ dùng chung dữ liệu. Chỉ vẽ cạnh trực tiếp theo hướng trong Neo4j. Chọn **Xem phiên bản và nguồn** để kiểm tra các quan hệ gắn riêng với phiên bản. Nút tác động pháp lý vẫn hiện trong cả hai chế độ.
- **Toàn bản** đếm văn bản, mục (kể cả trang, chương và phụ lục), phiên bản, nút và cạnh trong đích đã kiểm chứng. Tổng vector phân biệt là số tạo mới cộng số dùng lại của Builder. Nhiều phiên bản có thể dùng chung một vector. **Đang hiển thị** chỉ đếm ID nút khác nhau và cạnh trên trang hiện tại.

[Truy vấn chỉ đọc](../src/ctu_assistant/graph/explore.py) khóa đích theo registry, trả 12 kết quả và tối đa 8 cạnh mỗi trang. Mở một nút theo ID giữ danh sách ở trình duyệt. Bộ lọc văn bản đi từ tệp nguồn. Tìm chuỗi con trên mọi văn bản vẫn có thể quét nhiều nút. Khi API khởi động với đồ thị thường trực, tác vụ nền dùng EXPLAIN chuẩn bị truy vấn mở đầu. Trình duyệt không nhận vector, thông tin kết nối hay quyền gửi Cypher.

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
