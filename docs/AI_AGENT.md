# AI Agent

Mục tiêu là một Agent có thể trả lời từng ý, chỉ ra căn cứ và biết khi nào cần hỏi lại. Agent chọn bước tiếp theo dựa trên kết quả vừa đọc. Chương trình kiểm quyền, giới hạn công cụ, kiểm chứng và quyết định nội dung được phát.

## Hiện trạng

[Runtime LangGraph](../src/ctu_assistant/ai/runtime.py) có các nhánh tra trực tiếp, tìm kết hợp, xét hiệu lực, hỏi làm rõ, tiếp tục lượt và kiểm từng nhận định. [Các ca thử](../.scratch/ctu-ai-assistant-mvp/evidence/21/README.md) dùng nguồn tự tạo và mô hình giả. Chưa xác nhận chất lượng tiếng Việt, độ trễ hay khả năng tự chọn công cụ với Local LLM thật.

- [Bộ định tuyến](../src/ctu_assistant/ai/planning.py) còn dựa vào mẫu câu và biểu thức chính quy. Khi có nguồn, một số câu so sánh, nhiều ý hoặc còn thiếu dữ kiện có thể kết thúc ở `ABSTAINED` với lý do `needs_planner`. [Kiểm thử hiện tại](../tests/api/test_direct_citation.py) còn yêu cầu kết quả này cho một số ca.
- [Tìm kết hợp](../src/ctu_assistant/ai/retrieval.py) hiện gọi nhánh vector. Thiếu embedding hoặc sai cấu hình của bản phát hành có thể làm cả lần tìm thất bại. Tra nguyên văn theo định danh có đường riêng.
- [Bộ quy tắc](../src/ctu_assistant/ai/rules.py) xử lý phiên bản, điều kiện và xung đột. `structured_conditions_enabled` mặc định tắt. Không suy ra rằng mọi điều kiện trong văn bản đã được máy kiểm tự động.

## Cách điều phối mục tiêu

1. Xác định ý cần trả lời, người được hỏi tới, mốc xét và quan hệ phụ thuộc giữa các ý. Dùng mẫu cho lời giới thiệu. Với yêu cầu trích rõ số văn bản và điều khoản, tra trực tiếp và kiểm nguồn. Nếu người hỏi muốn biết điều khoản đó có áp dụng cho mình hay không, kiểm thêm điều kiện.
2. Chọn công cụ theo thông tin còn thiếu. Đọc kết quả, kiểm đúng phiên bản và tìm thêm khi có truy vấn hoặc quan hệ mới. Dùng lại căn cứ trên cùng bản phát hành.
3. Nếu thiếu dữ kiện của người hỏi có thể làm đổi kết luận, hỏi đúng dữ kiện đó. Nếu thiếu văn bản, tìm thêm hoặc nêu giới hạn. Không yêu cầu người dùng tự xác nhận hiệu lực hay phê duyệt thay nguồn.
4. Dừng khi đủ căn cứ, không tìm được hướng mới, hết thời gian hoặc hết lượt gọi. Dành ngân sách cho lần kiểm cuối, kể cả sau khi tiếp tục lượt chờ. Chỉ thử sửa khi có lỗi cụ thể để sửa.

| Công cụ | Khi nào dùng | Điều cần kiểm |
| --- | --- | --- |
| Exact Search | Biết số hiệu, điều, khoản hoặc mã | Đúng văn bản, vị trí và ngày xét. Hỏi phân biệt khi trùng định danh. |
| Full-text Search | Có cụm từ đặc trưng, tên đơn vị hoặc thuật ngữ | Đọc ngữ cảnh quanh chỗ khớp, kể cả ngoại lệ. |
| Vector Search | Người hỏi diễn đạt khác văn bản hoặc tìm từ khóa chưa đủ | Dùng embedding nội bộ khớp bản phát hành. Điểm gần nghĩa chỉ để xếp hạng. |
| Graph Traversal | Đã biết điểm xuất phát và cần lần theo sửa đổi, dẫn chiếu, chuyển tiếp, phân công hoặc biểu mẫu | Chỉ đi theo quan hệ được phép, giới hạn độ sâu và tránh lặp. |

Không cần chạy cả bốn công cụ cho mọi câu. Chỉ gộp thứ hạng khi có nhiều danh sách. Local LLM đề xuất công cụ và tham số có cấu trúc. Máy chủ kiểm tên công cụ, ID, kiểu dữ liệu và giới hạn trước khi chạy [truy vấn đã định nghĩa](../src/ctu_assistant/graph/queries.py). Coi câu hỏi, OCR, nội dung nguồn và bộ nhớ là dữ liệu có thể chứa chỉ dẫn giả. Không chạy Cypher do model sinh, đọc đường dẫn tùy ý hay cho Agent ghi tri thức.

## Kiểm chứng và trả lời

[Kiểm từng nhận định](../src/ctu_assistant/ai/answer.py) trên đoạn đọc lại từ bản đã ghim. Đối chiếu nguồn gốc, sửa đổi, điều chuyển tiếp, thời điểm, đối tượng, thẩm quyền, số, đơn vị tính, phủ định và ngoại lệ. Khi diễn giải, kiểm thêm ý nghĩa. Model không được bỏ qua lỗi mà chương trình phát hiện. Loại nhận định sai cùng mọi kết luận phụ thuộc, kể cả khi bản nháp đã được sửa.

Khi hai quy định xung đột, chỉ chọn một bên nếu có căn cứ về phạm vi, thẩm quyền và quy tắc ưu tiên. Nếu chưa phân xử được, dẫn cả hai và nêu điều còn vướng. Phân biệt đơn vị được giao việc theo văn bản với đầu mối gợi ý trong danh bạ.

| Kết quả | Khi sử dụng |
| --- | --- |
| `ANSWERED` | Đã trả đủ các ý. Với câu nghiệp vụ, từng kết luận đều có căn cứ đã kiểm. |
| `CLARIFY` | Cần người hỏi bổ sung một dữ kiện quyết định. Lưu câu hỏi, mã và hạn chờ. |
| `PARTIAL` | Có phần độc lập đã kiểm. Nêu rõ phần còn thiếu. |
| `ABSTAINED` | Ngoài phạm vi hoặc không đủ căn cứ để kết luận sau khi tìm. |
| `UNAVAILABLE` | Nguồn hoặc bước kiểm bắt buộc không hoạt động. Không phát bản nháp. |

Ví dụ, với câu “Giờ nghiên cứu được quy đổi thế nào và tôi có được thanh toán vượt giờ không?”, có thể trả quy tắc quy đổi nếu đã kiểm được. Cần căn cứ riêng cho thanh toán. Chỉ hỏi năm học hay loại hợp đồng nếu dữ kiện đó làm thay đổi kết quả. Chưa xác định quyền hưởng thì chưa tính số tiền.

Trả lời ngắn bằng tiếng Việt, nêu ngày xét và giả định ảnh hưởng đến kết luận. Hệ thống gắn trích dẫn từ ID đã kiểm và thêm lời nhắc đối chiếu văn bản chính thức khi kết luận về quyền lợi, nghĩa vụ hoặc điều kiện hưởng. Dùng cách xưng hô đã chọn hoặc cách gọi trung tính.

## Hội thoại và mô hình

- Ưu tiên dữ kiện vừa được đính chính, tách người hỏi khỏi người được hỏi hộ. Chỉ lấy các lượt liên quan trong cùng hội thoại. Tóm tắt khi cần, không dùng câu trả lời cũ thay cho nguồn. Lượt mới phải kiểm lại trên bản đang phục vụ.
- Giữ [checkpoint mã hóa](../src/ctu_assistant/ai/memory.py) để tiếp tục lượt chờ. Chỉ lưu trạng thái cần phục hồi. Tận dụng LangGraph khi còn phù hợp, giữ hành vi chờ, hủy và khôi phục khi thay đổi cách điều phối.
- [Bộ nhớ theo tài khoản](../src/ctu_assistant/ai/long_term.py) đã có đường tự trích và dùng lại giữa các hội thoại với adapter đủ điều kiện. **Hoãn tự ghi và tự dùng xuyên hội thoại** trong thiết kế mới. Giữ quyền xem, xóa và bảo vệ dữ liệu đã lưu. Xem [điểm cần kiểm khi nối model](OPERATIONS.md#model-và-kho-tri-thức).
- Chỉ dùng Local LLM và embedding tự vận hành. Giữ kiểm định dạng, số và ngày bằng mã. Hạn chế luật đoán nghĩa theo từ khóa, gọi model để lặp lại câu mẫu và lưu nhiều bản của cùng trạng thái. Chưa cần nhiều Agent, planner tổng quát hay Task Registry.
