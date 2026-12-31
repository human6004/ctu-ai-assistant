# AI Agent

Mục tiêu là một Agent có thể trả lời từng ý, chỉ ra căn cứ và biết khi nào cần hỏi lại. Agent chọn bước tiếp theo dựa trên kết quả vừa đọc. Chương trình kiểm quyền, giới hạn công cụ, kiểm chứng và quyết định nội dung được phát.

## Hiện trạng

[LangGraph](../src/ctu_assistant/ai/runtime.py) giữ đường mẫu và tra nguyên văn theo định danh. Với endpoint đã cấu hình, nút `agent_loop` đưa câu hỏi và [schema công cụ](../src/ctu_assistant/ai/agent.py) cho LLM. Mỗi lần chỉ nhận một lệnh hợp lệ. Sau khi đọc kết quả, model có thể tra thêm, hỏi lại, dừng hoặc đề xuất tối đa bốn nhận định độc lập với căn cứ riêng cho từng ý. Backend kiểm lại nhận định và tự gắn trích dẫn. Model dùng cho bước kiểm ngữ nghĩa cũng là model đã chọn.

- Tối đa 4 bước tìm, 16 lần gọi công cụ bên dưới, 8 lần gọi LLM và thời hạn chung theo `MODEL_TIMEOUT_SECONDS`. Dành hai lượt đọc lại cho nhận định và nguồn xung đột, kể cả sau khi chờ bổ sung. Khi lặp truy vấn, kết thúc tìm và chỉ trả phần có căn cứ hoặc dừng. Log công cụ chỉ chứa tên, bước, số kết quả và thời gian.
- Mỗi lần [truy xuất](../src/ctu_assistant/ai/retrieval.py) dùng kênh đã chọn. Khi có thêm kết quả, xét lại cả các điều đã tìm cùng phạm vi áp dụng và xung đột. Một ý dùng mã nguồn chưa cấp sẽ bị loại. RRF dành cho nhiều danh sách. Khi embedding lỗi hoặc khác cấu hình bản phát hành, bỏ kênh vector. Agent vẫn có thể tra bằng các kênh còn lại.
- Khi chưa xác định được yêu cầu, model có thể hỏi làm rõ trước khi tìm. Sau khi tra, chỉ hỏi thêm nếu luật hiệu lực hoặc phạm vi áp dụng xác định được dữ kiện còn thiếu. Không yêu cầu bổ sung chỉ vì kho trống. Khi hỏi tiếp, chỉ chuyển số hiệu và vị trí trích dẫn của lượt trước trong cùng hội thoại, cùng bản phát hành. Luôn tra lại.
- Model đánh dấu phần thiếu bằng loại thông tin. Hệ thống kiểm các ý trong cùng lượt, giữ phần độc lập đạt yêu cầu, dùng nhãn do hệ thống cung cấp để mô tả phần thiếu. Chất lượng tách ý và chọn nguồn còn tùy model. Phân tích phụ thuộc nhiều bước thuộc Cụm 4. Agent đọc điều kiện và ngoại lệ nguyên văn sau khi kiểm nguồn, thời điểm và đối tượng. Thiếu biểu thức không loại căn cứ, cũng không xác nhận quyền hưởng. Verifier đối chiếu từng diễn giải với nguồn. Chỉ luồng cũ ngoài Agent mới có thể bật `structured_conditions_enabled` để đọc phép so sánh đơn và ngoại lệ đúng/sai từ dữ liệu cũ. Đã bỏ bộ đánh giá biểu thức lồng nhau.

Khi truy vấn phiên bản điều khoản do văn bản khác sửa, trích dẫn ghi số văn bản gốc và căn cứ cập nhật. Vị trí gắn với văn bản chứa nội dung mới. Đề xuất từ [worker nhập liệu](KNOWLEDGE_GRAPH.md) chỉ phục vụ biên tập. Agent chỉ đọc bản phát hành đã kích hoạt.

## Cách điều phối mục tiêu

1. Xác định ý cần trả lời, người được hỏi tới, mốc xét và quan hệ phụ thuộc giữa các ý. Dùng mẫu cho lời giới thiệu. Với yêu cầu trích rõ số văn bản và điều khoản, tra trực tiếp và kiểm nguồn. Nếu người hỏi muốn biết điều khoản đó có áp dụng cho mình hay không, kiểm thêm điều kiện.
2. Chọn công cụ theo thông tin còn thiếu. Đọc kết quả, kiểm đúng phiên bản và tìm thêm khi có truy vấn hoặc quan hệ mới. Dùng lại căn cứ trên cùng bản phát hành.
3. Nếu thiếu dữ kiện của người hỏi có thể làm đổi kết luận, hỏi đúng dữ kiện đó. Nếu thiếu văn bản, tìm thêm hoặc nêu giới hạn. Không yêu cầu người dùng tự xác nhận hiệu lực hay phê duyệt thay nguồn.
4. Dừng khi đủ căn cứ, không tìm được hướng mới, hết thời gian hoặc hết lượt gọi. Dành ngân sách cho lần kiểm cuối, kể cả sau khi tiếp tục lượt chờ. Chỉ thử sửa khi có lỗi cụ thể để sửa.

| Công cụ | Khi nào dùng | Điều cần kiểm |
| --- | --- | --- |
| Exact Search | Biết số hiệu, điều, khoản hoặc mã | Đúng văn bản, vị trí và ngày xét. Hỏi phân biệt khi trùng định danh. |
| Full-text Search | Có cụm từ đặc trưng, tên đơn vị hoặc thuật ngữ | Đọc ngữ cảnh quanh chỗ khớp, kể cả ngoại lệ. |
| Vector Search | Người hỏi diễn đạt khác văn bản hoặc tìm từ khóa chưa đủ | Dùng embedding tự vận hành khớp bản phát hành. Điểm gần nghĩa chỉ để xếp hạng. |
| Graph Traversal | Đã biết điểm xuất phát và cần lần theo sửa đổi, dẫn chiếu, chuyển tiếp, phân công hoặc biểu mẫu | Chỉ đi theo quan hệ được phép, giới hạn độ sâu và tránh lặp. |

Không cần chạy cả bốn công cụ cho mọi câu. Chỉ gộp thứ hạng khi có nhiều danh sách. LLM đề xuất công cụ và tham số có cấu trúc. Máy chủ kiểm tên công cụ, ID, kiểu dữ liệu và giới hạn trước khi chạy [truy vấn đã định nghĩa](../src/ctu_assistant/graph/queries.py). Coi câu hỏi, OCR, nội dung nguồn và bộ nhớ là dữ liệu có thể chứa chỉ dẫn giả. Không chạy Cypher do model sinh, đọc đường dẫn tùy ý hay cho Agent ghi tri thức.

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
- [Bộ nhớ theo tài khoản](../src/ctu_assistant/ai/long_term.py) mặc định tắt tự đọc và ghi xuyên hội thoại, kể cả với model cục bộ. Chủ tài khoản vẫn có thể xem, xóa mục đã lưu.
- Chọn endpoint LLM và phạm vi dữ liệu được duyệt. Chỉ dùng embedding tự vận hành. Xem [phạm vi dữ liệu được phép gửi](OPERATIONS.md#model-và-kho-tri-thức). Không tự chuyển nhà cung cấp khi gặp lỗi.
- [Adapter Colab](../src/ctu_assistant/ai/colab.py) chỉ dùng trong [phiên terminal công khai](OPERATIONS.md#colab-và-gpu-riêng). [XGrammar trên GPU](../deploy/colab_gpu.py) giới hạn mỗi bước theo cặp tên và schema của các hàm đang được phép, hoặc schema verifier. Model vẫn tự chọn bước. Kiểm lại bằng Pydantic, chính sách và nguồn trên laptop. Đúng cấu trúc chưa bảo đảm đủ căn cứ.
