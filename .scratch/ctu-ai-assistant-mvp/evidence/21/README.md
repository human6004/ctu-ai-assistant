# Ticket 21 · Trả lời tình huống sau khi kiểm chứng toàn bộ nhận định

Ngày 27/12/2026. Nhánh `feat/21-verified-scenario` tách từ `origin/master` tại `ae071282523099dd233caf0b5aeb69e64fe7dc70`, đã gồm Ticket 20. [Ticket và tiêu chí](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/21-kiem-chung-toan-bo-cau-tra-loi.md) · [Spec](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/spec.md) · [Luồng H1](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/docs/AI_PIPELINE.md#7-kiểm-chứng-và-hiển-thị-câu-trả-lời).

## Phạm vi thử

S1 dùng FastAPI, PostgreSQL 17.11 và Neo4j 5.26 tạm. Fixture dựng Graph Release qua Builder, duyệt và kích hoạt theo vai trò. Adapter `ChatModelPort` trả bản nháp và báo cáo ngữ nghĩa định trước. Adapter embedding dùng vector thử. Hệ thống chạy Retrieval, đọc lại nguồn, Legal Rules, Answer Verifier, Decision Policy, lưu và phát sự kiện thật. Mỗi ví dụ bên dưới chỉ mô tả văn bản thử.

S3 dùng [bảng đối chiếu](../../../../tests/rules/test_claim_quantities.py) không I/O. So sánh số kèm đơn vị, phần trăm, tiền, định mức, ngày, thời hạn và nhóm đối tượng. Có đối chứng 270 giờ chuẩn với 270 ngày, 1 triệu VND với 1 triệu USD, 07 ngày làm việc với 07 ngày hoặc 07 tháng. Ngày 01/02/2026 khớp 2026-02-01. Năm trong ngày không được tính thành số tiền.

## Đối chiếu tiêu chí

1. **Claim và căn cứ.** [Ca S1 nhiều Claim](../../../../tests/api/test_direct_citation.py) giữ một nghĩa vụ có căn cứ, thay riêng nhận định thứ hai. Chặn phiên bản cũ, tham chiếu lạ, số sai, câu thừa, thêm đối tượng, điều kiện, ngoại lệ và đơn vị bịa kể cả khi adapter sẵn sàng trả `SUPPORTED`. Ca đúng số nhưng đổi nghĩa vụ thành miễn nộp đi qua kiểm ngữ nghĩa. [Phạm vi và xung đột](../../../../tests/api/test_applicability_conflict.py) đối chiếu hồ sơ và hỏi thay. [Hiệu lực](../../../../tests/api/test_temporal_versioning.py) kiểm cả điều khoản phụ thuộc bản sửa đổi. Hệ thống tạo Citation theo bản đọc lại. Dùng cấu trúc Claim hiện có, bổ sung vai trò kết luận hoặc điểm chính trong bản nháp. Giữ hợp đồng REST và SSE. `blocks` vẫn PROPOSED.
2. **Sửa có giới hạn.** Các ca `test_scenario_rechecks_the_entire_replacement_and_marks_omissions` kiểm sửa đúng, bỏ Claim, đổi cả Claim từng đúng, sai toàn bộ ở lần sau và chỉ còn phần thiếu. Chỉ tái dùng phần đã kiểm trên cùng căn cứ và dữ kiện. Khi thiếu phần sửa đổi, loại cả nhận định phụ thuộc, giữ phần bồi dưỡng độc lập. Không còn phần đạt thì `ABSTAINED`. [Hồi quy truy xuất](../../../../tests/api/test_hybrid_retrieval.py) đối chiếu `PARTIAL` với hành động policy và bản lưu, kể cả khi không có lượt sinh lại.
3. **Lỗi bắt buộc.** Báo cáo thiếu, trùng, thừa mã hoặc adapter kiểm ngữ nghĩa lỗi đều trả `UNAVAILABLE`, không trả Claim hay Citation từ bản nháp. Có ca lỗi ở lần sửa sau khi lần đầu đã có phần đạt. Kiểm thêm nguồn đọc lại không nhất quán, sai Graph Release và [Verifier lỗi khi có xung đột](../../../../tests/api/test_applicability_conflict.py). Không có Evidence Judge hoặc cờ tắt Verifier trong mã được kiểm.
4. **P9/H1.** Đối chiếu `run.started`, tiến trình, `answer.delta` với `segment_id` và `claim_ids`, sự kiện `citations` và `run.completed`. Với bản sửa, cả hai lần kiểm kết thúc trước khi phát nội dung. So văn bản, Claim, bản nguồn và trích dẫn với GET lịch sử. Kiểm dấu hiệu bản nháp và lỗi adapter trong SSE, lịch sử và log thu bởi pytest. Ca tra nguyên văn kiểm phát lại từ `Last-Event-ID`. Hành động `ANSWER` tương ứng `ANSWERED`, `ABSTAIN` tương ứng `ABSTAINED`.
5. **Trình bày.** Đặt kết luận trước điểm chính dù adapter gửi ngược. Đổi lần lượt Thầy/Cô, trung tính và Anh/Chị qua hồ sơ thử. Không dùng lời hỏi giới tính do adapter thêm. Nêu giả định hồ sơ ảnh hưởng kết quả. Lý do phần thiếu dùng nhãn hệ thống, không chép mô tả tự do của model. Chat dùng văn bản React cho câu trả lời và nguyên văn.
6. **F-08.** Hệ thống gắn mẫu thử cho kết luận về quyền lợi, nghĩa vụ hoặc điều kiện hưởng trên `ANSWERED` và `PARTIAL`. Kiểm câu hỏi thời hạn, kết luận nghĩa vụ, số lần xuất hiện của mẫu và câu tra nguyên văn đối chứng. Nội dung chính thức vẫn TBD.

## Kiểm trên trình duyệt

Chromium headless riêng mở bản build Web mặc định qua HTTPS loopback với FastAPI, Graph Release và tài khoản USER thử. Gửi ba câu hỏi, chờ SSE, đối chiếu nội dung và thẻ trong khung tin nhắn trước và sau F5. Không phát hiện lỗi JavaScript. Ảnh chụp phần trả lời sau khi mở lại.

- [Trả đủ](answered.png) có hai Claim cùng viện dẫn Khoản 2 Điều 5, hai thẻ tương ứng và khuyến cáo dùng Thầy/Cô.
- [Trả một phần](partial.png) giữ nghĩa vụ nộp, nêu giới hạn về trường hợp miễn, có một thẻ và cảnh báo. Không hiển thị khẳng định được miễn do adapter tạo.
- [Tra nguyên văn](quote.png) chỉ ghi nguyên văn và thẻ. Dòng nhắc chung dưới ô nhập của giao diện có sẵn, tách biệt với khuyến cáo trong nội dung tin nhắn.

## Kiểm thử khi triển khai ngày 27/12/2026, trước review cuối

- Lượt toàn bộ `uv run --locked pytest -v` đạt 513/515. Hai ca trong `test_hybrid_retrieval.py` thất bại do quy tắc xét “trường hợp” ở vế sau loại cả vế đầu độc lập. Đã sửa, bổ sung đối chứng và chạy lại cả hai ca đạt. Một lượt hồi quy khác gặp `heartbeat` hợp lệ khi chờ tra nguyên văn. Kiểm thử chỉ bỏ qua sự kiện này nếu không chứa dữ liệu, vẫn kiểm thứ tự và nội dung các sự kiện khác.
- Các lượt kiểm lại đạt 229/229, 105/105 và 225/225. Lượt cuối gồm 51 ca trích dẫn, 10 ca truy xuất và 164 ca Legal Rules. Đối chiếu mã ca kiểm thử với `pytest --collect-only -q` cho thấy 533/533 ca hiện tại đã có kết quả đạt, gồm 288 ca riêng biệt trong các nhóm kiểm lại và 245 ca từ lượt toàn bộ. Không cộng trùng giữa các lượt. Chưa chạy lại toàn bộ 533 ca trong một lượt trên bản cuối.
- Web đạt 229/229 Playwright qua `deploy/test-web.ps1` với Compose tạm, 21/21 ca Node. Ba luồng Chromium riêng ở trên dùng bản build mặc định và được kiểm lại sau sửa cuối, ảnh sau tải lại trùng khớp từng byte.
- `uv lock --check`, Ruff, định dạng và mypy đạt trên 60 tệp Python. Xuất OpenAPI, sinh SDK, lint, TypeScript và build Web đạt. Vite có cảnh báo chỉ thị `use client` của `lucide-react`. Không đổi hợp đồng công khai hoặc dependency.
- Hai lượt rà soát độc lập theo tiêu chuẩn mã và đặc tả phát hiện các trường hợp mất phần đúng khi hết hạn mức, thiếu căn cứ đi kèm, bỏ phần thiếu khi sinh lại, nhầm tiền tệ hoặc nhóm áp dụng, thiếu khuyến cáo và mất nhãn thời hạn. Đã sửa, thêm đối chứng và rà lại các thay đổi. Không còn phát hiện mở từ hai hướng rà soát.

Để kiểm lại 288 ca liên quan từ thư mục gốc, chạy từng lệnh với Docker hoạt động. Nhóm cuối gồm chín ca hiệu lực đã chạy cùng nhóm đầu trong lượt 229 ca trước khi bổ sung năm ca điều kiện.

```powershell
uv run --locked pytest -v tests/api/test_hybrid_retrieval.py tests/api/test_direct_citation.py tests/rules
uv run --locked pytest -v tests/api/test_applicability_conflict.py tests/api/test_clarification_resume.py tests/api/test_conflict_h1.py tests/api/test_contact_guidance.py tests/api/test_responsible_unit.py
uv run --locked pytest -v tests/api/test_temporal_versioning.py
```

## Review độc lập trước PR ngày 27/12/2026

Đối chiếu toàn bộ thay đổi từ `ae07128`, cả tệp mới và ba ảnh, với AGENTS.md, ticket gốc, spec, CODEBASE_DESIGN và AI_PIPELINE. Mốc 533 ca phía trên thuộc bản trước review. Bản gửi PR thu thập 554 ca bằng `uv run --locked pytest --collect-only -q`.

### Standards Review

- [S1, sinh lại](../../../../tests/api/test_direct_citation.py) tái hiện trường hợp lần đầu sai toàn bộ, lần sau bỏ thời hạn hoặc sao chép nghĩa vụ sang mã khác. Giữ mã và nhãn phần cần sửa, chuẩn hóa khoảng trắng, Unicode và dấu kết câu khi so trùng. Các ca này trả `PARTIAL` kèm giới hạn.
- Khi Verifier bác lại nhận định từng đạt, loại nhận định đó và phần phụ thuộc. Giữ nhận định độc lập còn căn cứ cùng trích dẫn, không ghi phần đã phục hồi vào danh sách thiếu. Nếu hết phần đạt thì `ABSTAINED`. Báo cáo sai schema ở lần gọi cuối vẫn trả `UNAVAILABLE`.
- Kiểm lại qua SSE và GET lịch sử. Phân biệt câu trả lời với câu hỏi và nguyên văn nguồn có chứa cùng cụm từ. Review lại sau sửa không còn phát hiện.

### Spec Compliance Review

- [S3](../../../../tests/rules/test_claim_quantities.py) kiểm chu kỳ đứng trước hoặc sau số tiền, phân biệt nhóm chức danh, giữ điều kiện thâm niên và ngoại lệ tập sự. F-08 bao gồm quyền nghỉ và thưởng trong câu tra cứu chung, vẫn loại trừ tra nguyên văn.
- [S1, căn cứ ưu tiên](../../../../tests/api/test_conflict_h1.py) kiểm khi một bên so sánh bị bác. Chỉ loại nhóm hỗ trợ hội thảo thiếu căn cứ, giữ mức hỗ trợ in giáo trình độc lập. Review lại cả sáu tiêu chí không còn phát hiện chặn nghiệm thu.

### Kết quả chọn lọc

- S3 đạt 44 ca qua các nhóm số liệu, đối tượng, điều kiện và F-08. S1 đạt 7 ca trong `test_conflict_h1.py` và 37 ca trích dẫn, tình huống và sửa bản nháp ở lượt kiểm tích hợp cục bộ. Sau khi bổ sung biến thể, nhóm sinh lại đạt 11/11 qua hai lượt (9 đạt, sửa phạm vi assertion rồi kiểm lại 2 đạt). Các nhóm giao nhau, không cộng dồn.
- Ruff, định dạng và mypy đạt trên các tệp sửa trong đợt review. Đã xem lại ba ảnh Chromium sau tải lại phía trên. Không đổi client, không chạy lại Playwright. Full regression Python, kiểm chất lượng và audit dùng [CI trên GitHub Actions](https://github.com/human6004/ctu-ai-assistant/actions/workflows/ci.yml) theo SHA của PR và commit squash trên master.

## Giới hạn

Phương pháp kiểm ngữ nghĩa vẫn EXPERIMENTAL. Ca thử xác minh cách hệ thống dùng phán quyết của adapter, không đo độ chính xác ngữ nghĩa trên câu hỏi tự do. Quy tắc tiếng Việt chỉ bao phủ mẫu đã nhận diện. Với điều kiện hoặc ngoại lệ khó đối chiếu, ưu tiên nguyên văn. Không đọc dataset, gọi Local LLM hay dịch vụ model ngoài. Không triển khai H2, H3, Evidence Judge, Planner nhiều vế hoặc giao diện mới.
