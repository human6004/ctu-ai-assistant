# Ticket 08 · Đối chiếu quan hệ trên staging

24/12/2026 · Nhánh `codex/08-relations` từ `384dbe1` trên master. [06](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/06-kiem-tra-snapshot-thu.md) đã merge ở `5f8d8a8`, [07](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/07-dung-dieu-khoan-tren-staging.md) ở `384dbe1`. [Ticket 08](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/08-doi-chieu-quan-he-phap-ly.md) dùng lại job và khóa staging của hai ticket này.

## Chạy lại Seam 2

```powershell
uv sync --locked --python 3.12
uv run --locked pytest -v tests/builder/test_staging.py -k test_rel_
uv run --locked pytest -q --durations=5
```

[Test staging](../../../../tests/builder/test_staging.py) tạo PostgreSQL 17.11 và Neo4j 5.26 Community bằng Testcontainers. Mỗi ca dùng thư mục tạm, snapshot UTF-8 tự tạo và embedding giả. Từ `registry.enqueue`, chạy `worker.run_once` rồi `worker.stage`. Kiểm trạng thái qua `registry.get_job`, đọc lại quan hệ trên Neo4j và đối chiếu với dữ kiện cố định trong fixture.

[Worker](../../../../src/ctu_assistant/worker.py) dừng tại `Readback`. [Báo cáo](../../../../src/ctu_assistant/builder/verify.py) nằm ở `staging.relations`. `sourced` và `derived` lấy từ staging, phân biệt bằng nguồn và quy tắc sinh. `pending` từ bước ánh xạ giữ lý do để tìm lại bản ghi. `questions` đếm kết quả của từng mẫu khi không lọc ngày. Ca `test_rel_questions` gọi lại chính các mẫu này với dữ kiện và mốc ngày cụ thể để kiểm nội dung. Số dòng dương tự nó chưa chứng minh câu trả lời đúng.

## Kết quả từng tiêu chí

| AC | Ca kiểm thử | Quan sát |
|---|---|---|
| 1 | `catalog`, `unresolved` | Phân biệt căn cứ, hai cấp dẫn chiếu, hướng dẫn, hợp nhất và chuyển tiếp. Không sinh LegalEffect do hợp nhất. Nhãn chưa phân loại có nguồn và đích giữ trên cạnh UNCLASSIFIED, cấm dùng trực tiếp. Thiếu nguồn, sai vị trí, trùng vị trí hoặc nhãn mâu thuẫn đều có cảnh báo. |
| 2 | `effects`, `dates`, `basis_history` | 12 sự kiện thuộc 8 loại. EXPIRE có nguồn thời hạn, không cần CAUSES từ văn bản khác. Hai lần tạm ngưng. Đính chính thiếu nội dung đã duyệt không đổi phiên bản. Từ chối mốc thời gian dạng số. |
| 3 | `versions`, `verified_changes`, `effects` | Hạn 5 ngày đổi thành 7 ngày từ 01/02. Sửa đổi 01/03 còn nguyên văn riêng. Bãi bỏ 01/04 kết thúc bản 7 ngày, không sinh bản tiếp. Bãi bỏ điều khoản chưa xác minh nội dung không gắn TERMINATES và vào danh sách chờ. Thử thêm chuỗi bổ sung, đính chính, thay thế theo thứ tự nhập ngược. Cạnh dẫn xuất giữ effect_id, rule và direct_basis=false. |
| 4 | `application`, `questions` | Truy nghề nghiệp, quan hệ việc làm và điều kiện nguyên văn cùng đoạn nguồn. Nhãn sinh viên trên văn bản không loại giảng viên. Đề xuất chưa xác minh không tạo Subject. Đổi tên X→A từ 01/02, tách B khỏi A từ 01/05, A và B nhập vào C từ 01/09, mỗi cạnh có đoạn nguồn. Kiểm biên ngày chức năng. |
| 5 | `forms`, `questions` | Mẫu 2 có tệp riêng, thay mẫu 1, không chép nội dung phụ lục và không kế thừa ngày hết hiệu lực 01/10. Có APPEARS_IN, ATTACHED_TO, ISSUES_FORM, USES_FORM, REQUIRES_FORM. Chỉ một bước và một yêu cầu bắt buộc đủ căn cứ. Cảnh báo mẫu chưa rõ, bước tự suy diễn và yêu cầu không khớp nguồn. |
| 6 | `questions`, `basis_history` | Tám [mẫu đọc đăng ký](../../../../src/ctu_assistant/graph/queries.py) chạy trên cùng staging. Đối chiếu dưới đây. |

Tên ca trong bảng có tiền tố `test_rel_`.

## Đối chiếu KNOWLEDGE_GRAPH §9

1. `version` trả bản TEST/3 ngày 31/03 và nội dung mới do TEST/4 tạo ngày 01/05.
2. `effects` trả AMEND từ TEST/4 vào Điều 1 ngày 01/04. Không thấy ở 31/03.
3. `bases` trả TEST/2 còn hiệu lực 01/05, hết hiệu lực 01/10. Fixture riêng kiểm sáu mốc qua tạm ngưng, tiếp tục, hết khoảng ngưng và hết hạn. Bãi bỏ chưa xác minh không được tính.
4. `application` trả điều kiện cho giảng viên tại A về hồ sơ. Nhãn cấp văn bản không tạo kết quả cho sinh viên.
5. `responsibility` trả A và đoạn nguồn cho bước 1 của P.
6. `comparison` trả cả quy định chung mới của CTU và quy định tại A.
7. `transition` trả bản cũ cho hồ sơ ngày 31/03. Loại hồ sơ ngày 01/04 và hết khoảng chuyển tiếp từ 01/07.
8. `functions` trả A cùng đoạn nguồn ngày 01/05, không trả ở 30/01 hoặc 01/08.

## Giới hạn

- Quy ước thử `trial-2`. [Ánh xạ](../../../../src/ctu_assistant/builder/relations.py) dùng khóa và vị trí chính xác. Quan hệ danh mục đi qua `relations`. Tệp, lịch sử biểu mẫu và bước dùng khai báo có cấu trúc trong `forms` và `procedures`. Căn cứ bắt buộc do fixture đã xác minh khai báo, kiểm đoạn trích khớp nguyên văn.
- Bản thay nội dung đã xác minh dùng `units[].amends` của 07, có thêm loại tác động. Chỉ có mô tả sửa đổi thì giữ riêng nguyên văn và cảnh báo, không ghép. Bãi bỏ điều khoản dùng `content_verified` để kết thúc phiên bản hiện hành.
- `version`, `application` và `comparison` chỉ lọc theo khoảng hiệu lực của phiên bản và đơn vị. Bãi bỏ, thay thế, hết hạn hay tạm ngưng cấp văn bản chỉ được `bases` xét. Chọn phiên bản theo các tác động này thuộc [17](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/17-hieu-luc-va-chuyen-tiep.md).
- Văn bản thử khai báo đơn vị ban hành bằng tên của 07, nên `ISSUED_BY` trỏ tới node khác với Organization có khóa trong `organizations`. Thống nhất `org_id` trên nguồn thật thuộc [13](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/13-anh-xa-van-ban-that.md). SUPPLEMENT chưa tạo LegalUnit mới.
- `questions` chỉ là số dòng của từng mẫu. Kết luận đạt, sai hay chưa kiểm thuộc báo cáo [09](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/09-xac-minh-va-phe-duyet-release.md).
- Chỉ thử truy vấn theo phạm vi, dữ kiện và khoảng ngày đã khai báo. Không tự diễn giải điều kiện tự do, phân xử mâu thuẫn hay chọn quy định ưu tiên. Chưa chốt B-01 hoặc schema vật lý. Không đọc dataset thật, chạy model local, triển khai 09, phê duyệt hay kích hoạt release.

## Kiểm tra hồi quy

- Python 3.12.10, pytest 9.2.0. Chạy riêng 10/10 ca Ticket 08 trong 55,51 giây. Lượt cuối sau review, toàn bộ pytest đạt 250/250 trong 295,98 giây, gồm 55 ca Builder, kiểm ranh giới import, image API và proxy.
- Ruff check, Ruff format --check, mypy trên src và tests đều qua (38 tệp). Git diff --check sạch.
- Node 24.15.0 đạt 21/21. ESLint, sinh OpenAPI và SDK, TypeScript và Vite build đều qua theo lệnh quality trong [CI](../../../../.github/workflows/ci.yml). Không đổi giao diện, không chạy Playwright hoặc APK.
- Khi làm TDD, job ban đầu từ chối các trường mới. Ca tám câu hỏi thiếu kết quả trong registry. Ca ngày dạng số và ca căn cứ bị tạm ngưng phát hiện sai lệch trước khi sửa. Lượt hồi quy đầu phát hiện vòng import và một kỳ vọng chưa tính cảnh báo nội dung. Đã tách GraphPlan, giữ giao diện 07 và đối chiếu đủ bảy cảnh báo của ca tám tác động theo vị trí và lý do.

## Review độc lập

Hai subagent rà song song trên diff từ `384dbe1`. Standards đối chiếu AGENTS.md, CODEBASE_DESIGN, ADR và mức tối giản. Spec đối chiếu 6 AC, KNOWLEDGE_GRAPH §4–§6, §9 và KG_BUILDER §3.2.

- **Vòng 1.** Spec phát hiện bãi bỏ điều khoản chưa xác minh nội dung không có cảnh báo chờ xác minh, phiên bản vẫn hiện hành mà người rà soát không thấy. Đã viết kỳ vọng đỏ trong `test_rel_effects` rồi thêm REPEAL vào nhóm cảnh báo `unverified_content`. Bổ sung kiểm hướng, ngày và đoạn nguồn của bốn cạnh lịch sử đơn vị trong `test_rel_application`. Standards yêu cầu đặt `model_config` đầu `Unit`, truy vấn đọc lại dùng định tuyến READ và cập nhật bảng trạng thái tracker.
- **Giữ nguyên có lý do.** `graph_plan.py` giữ GraphPlan dùng chung để tránh vòng import, `plan` vẫn xuất lại giao diện 07. Không tách hàm, đổi tên hay thêm kiểu mới vì không thuộc AC. Ba giới hạn chuyển cho 09, 13 và 17 ghi ở mục trên.
- **Vòng 2.** Cả hai trục APPROVE. Spec chạy lại 37/37 ca staging, Standards chạy Ruff, mypy và 19/19 ca ranh giới import. Còn hai điểm Low không chặn: bãi bỏ đã xác minh nhưng không trúng khoảng phiên bản nào thì không có cảnh báo, và tác động nội dung khai qua `relations` luôn chờ xác minh vì bản thay chỉ vào qua `units[].amends`.
