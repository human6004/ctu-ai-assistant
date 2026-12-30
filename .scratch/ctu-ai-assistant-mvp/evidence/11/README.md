# Ticket 11 · Tra điều khoản và hỏi ngắn có trích dẫn từ Graph Release thử

25/12/2026 · [Ticket 11](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/11-tra-truc-tiep-co-trich-dan.md) · [Hợp đồng REST và SSE](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/docs/API_DESIGN.md#43-các-loại-sự-kiện) · [Kiểm thử Seam 1](../../../../tests/api/test_direct_citation.py)

Nhánh `feat/11-direct-citation` từ `master` (`61f537d`). Phụ thuộc [Ticket 10](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/10-kich-hoat-va-rollback-release.md) đã hoàn tất. Kiểm thử chạy trên PostgreSQL 17.11 và hai instance Neo4j 5.26 Community thật qua Testcontainers. Snapshot thử đi qua quy trình đầy đủ `POST /releases/jobs` → Builder `run_once` / `stage` / `verify_release` → `LEGAL_OFFICER` phê duyệt → `ADMIN` kích hoạt. Chỉ giả lập `ChatModelPort` và `EmbeddingPort`; không thay bộ truy xuất hay Answer Verifier, không dùng dataset thật hay model local.

## Đối chiếu nghiệm thu

1. **AC1 — Exact không cần LLM sinh và Vector đúng cấu hình embedding.**
   - `test_exact_lookup_returns_verbatim_with_citation_without_llm`: tra `"Khoản 2 Điều 5"` (và `"Điều 5, khoản 2"`) kèm số hiệu `"01/2026/QĐ-ĐHCT"` lấy đúng nguyên văn phiên bản sửa đổi còn hiệu lực tại `as_of` (`07 ngày làm việc`, từ `2026-02-01`) thay vì bản cũ hết hiệu lực (`05 ngày làm việc`). `ChatModelPort` và `EmbeddingPort` đều gọi 0 lần. Điều khoản không tồn tại trả `ABSTAINED` (`insufficient_evidence`).
   - `test_vector_lookup_answers_paraphrased_question_with_citations`: câu diễn đạt khác (`"Mức chi tối đa cho mỗi đợt công tác phí là bao nhiêu?"`) đi đường trực tiếp `direct_retrieval` (không qua Planner), dùng đúng `EmbeddingProfile` của release (`trial-embed-v1`, 4 chiều, `l2`), truy vấn index `unit_vector` của Neo4j thật và trả `ANSWERED` kèm Citation `Khoản 1 Điều 8` (`1.500.000 đồng`, trang 2).
2. **AC2 — Router ưu tiên quy tắc, Local LLM kiểm Pydantic, không ép câu nhiều ý định.**
   - `test_router_rules_first_pydantic_validation_oos_and_multi_intent`: chào hỏi, ngoài phạm vi rõ ràng, tra Exact và so sánh nhiều điều khoản do quy tắc định tuyến (0 lần gọi LLM Router). Câu tự nhiên mơ hồ gọi `ChatModelPort.structured("router", ...)` kiểm bằng `RouteClassification` (Pydantic `extra="forbid"`). Đầu ra hỏng schema thử lại tối đa 1 lần cùng model; tiếp tục lỗi trả `UNAVAILABLE` (`model_unavailable`). Nhận diện ý định theo nhiệm vụ, độ phức tạp, ngoài phạm vi và dữ kiện (`slots`). Câu nhiều ý định (`["deadline", "amount_limit"]`, `"Khoản 2 Điều 5 ... và cho biết mức công tác phí?"`) hoặc `complexity="complex"` trả `ABSTAINED` (`needs_planner`), không gọi generator hay ép vào đáp án ngắn.
3. **AC3 — Đọc lại căn cứ, kiểm chứng H1 + Answer Verifier, thứ tự SSE.**
   - Mọi Claim đi qua `verify_draft`: đọc lại `version_id` từ Neo4j trong giao dịch chỉ đọc (`READ_ACCESS`), kiểm `release_id`, khớp nguyên văn với `SourceFragment`, kiểm hiệu lực tại `as_of` (gồm tác động chấm dứt/tạm ngưng), kiểm số/ngày xác định và kiểm hỗ trợ ngữ nghĩa bắt buộc (Answer Verifier).
   - Thứ tự SSE: `run.started` → `progress` (`understanding`, `retrieving`, `checking_validity`, [`generating` cho Vector], `verifying`) → `answer.delta` (kèm `claim_ids`) → `citations` → `run.completed` (`ANSWERED`). Không có `answer.delta` hay `citations` trước bước kiểm chứng. Kiểm thêm nối lại `Last-Event-ID` sau `answer.delta` phát lại đúng `citations` và `run.completed`.
4. **AC4 — Hệ thống gắn Citation theo `evidence_refs` và lưu mã hóa đầy đủ.**
   - Hệ thống tự dựng `Citation` từ căn cứ đã đọc lại; LLM chỉ trả `evidence_refs`. Tin nhắn giải mã từ `GET /conversations/{id}/messages` khớp với `claim_ids` trong `answer.delta`, `as_of` và `citations` trong SSE. `claims` lưu cả `kind`, nội dung và `evidence_refs`. Đối chiếu `citations` (`claim_id`, `document.{doc_id, number, title, issuer}`, `unit_id`, `unit_path`, `version.{version_id, valid_from, valid_to}`, `quote`, `source_ref`, `source.{fragment_id, page, offset, length, sha256}`), `as_of` và `release_id`. Cấu trúc `unit_path` thật tiếp tục giữ `TBD`.
5. **AC5 — Chặn sai phiên bản/số/ngày/nghĩa, không lộ bản nháp, lỗi nguồn/embedding trả `UNAVAILABLE`, cách ly staging.**
   - `test_verifier_blocks_wrong_version_number_date_meaning_and_never_leaks_draft`: thử riêng sai phiên bản (trích V1 hết hiệu lực dù LLM verifier báo `SUPPORTED`), sai số (`12 ngày`), sai ngày (`01/09/2026`), đúng số nhưng sai nghĩa (`được miễn nộp` → Answer Verifier báo `UNSUPPORTED`), lỗi Answer Verifier (`UNAVAILABLE`, không mặc định đạt), câu thừa không gắn Claim, tham chiếu lạ và phục hồi trong giới hạn 1 lần sinh lại. Bản nháp lỗi không bao giờ xuất hiện trong SSE hay PostgreSQL.
   - `test_source_embedding_failure_and_staging_isolation`: release mới chỉ ở `Verified`/`Approved` trên `neo4j-blue` (chưa kích hoạt) hoặc bản R2 trên `neo4j-green` khi R1 đang active trên `neo4j-blue` không bao giờ bị đọc. Neo4j không kết nối được trả `UNAVAILABLE` (`source_unavailable`). Embedding lỗi, vector 0 hoặc lệch `EmbeddingProfile` của release khiến đường Vector trả `UNAVAILABLE` (`source_unavailable`), trong khi đường Exact không cần embedding vẫn đạt `ANSWERED`.

## Kiểm tra giao diện Web trên Chromium

Chạy bản build mặc định (`client/dist`) cùng FastAPI, PostgreSQL 17 và Neo4j 5.26 thật có release thử đã kích hoạt. Đăng nhập bằng tài khoản `USER`, hỏi cả ca Exact (`Khoản 2 Điều 5`, `01/2026/QĐ-ĐHCT`) và ca Vector (`Mức chi tối đa cho mỗi đợt công tác phí là bao nhiêu?`), mở chi tiết nguồn, sau đó tải lại trang (`F5`).

- [Thẻ Citation Exact trực tiếp qua SSE](citation-exact-live.png) (1440×900)
- [Hai thẻ Citation sau khi tải lại trang trên Desktop](citation-reloaded-desktop.png) (1440×900)
- [Thẻ Citation và đối chiếu nguồn sau tải lại trên Mobile](citation-reloaded-mobile.png) (390×844)

Kết quả: cả hai thẻ hiển thị đúng trước và sau F5 (số hiệu, tiêu đề, cơ quan ban hành, đơn vị pháp luật, khoảng hiệu lực, nguyên văn, ngày xét `as_of`, `release_id`, mã Claim/văn bản/đơn vị/phiên bản và vị trí trang/offset/fragment). Không có thẻ `<a>`, `<img>`, `<script>` trong vùng tin nhắn, không tràn ngang ở 1440×900, 820×1180, 390×844 và 320×640. Mở chi tiết văn bản gốc giữ cho Ticket 32.

## Lệnh và kết quả trước review

```powershell
uv run --locked ruff check src tests
uv run --locked ruff format --check src tests
uv run --locked mypy src tests
uv run --locked uv lock --check
uv run --locked python src/export_openapi.py
npm --prefix client run generate
npm --prefix client run lint
npm --prefix client run build
node --test client/tests/*.unit.ts client/tests/*.test.ts
uv run --locked pytest -v
```

- `ruff check`, `ruff format --check` (44 tệp), `mypy --strict` (44 tệp), `uv lock --check`: **đạt**.
- `export_openapi.py`, `openapi-ts`, ESLint `--max-warnings 0`, `tsc --noEmit`, `vite build`: **đạt** (còn 2 cảnh báo `MODULE_LEVEL_DIRECTIVE` sẵn có của `lucide-react`).
- Node unit tests: **21/21 đạt**.
- Pytest toàn bộ: **286/286 đạt** trong 669,19 giây (0 lỗi, 0 bỏ qua), gồm 5 nhóm kiểm thử Ticket 11, 115 ca API 01/02/04/29/38, 86 ca Builder 06–10, 38 ca CI (import, chẩn đoán, quét image `api` và `proxy`), 42 ca Decision Policy 15.
- Playwright hồi quy trên Compose thử riêng (`VITE_UI_PREVIEW=0`, cổng 9443): **36/36 đạt** trong 1,5 phút (`chat.spec.ts` 34/34 + `production04.spec.ts` 2/2). Đã dọn stack, volume, secrets và image thử.
- Chromium kiểm thẻ Citation trên PostgreSQL + Neo4j thật: **đạt** (`{"ok":true,"cards":2}`).

## Kiểm lại sau review độc lập

So với `61f537d`, tính cả file chưa theo dõi. Dùng Seam 1 đã chốt tại [spec](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/spec.md#ba-seam-kiểm-thử-đã-chốt). Dựng release qua Builder, phê duyệt và kích hoạt trên Testcontainers. Các ca sai nguồn chỉ tác động vào fixture tạm.

### Standards

- Dùng ngày xét từ server xuyên suốt truy xuất, H1, SSE và lịch sử. Không lấy ngày trên máy khách. Đối chiếu số có dấu và phần thập phân, chỉ chấp nhận ngày khớp nguyên văn. Ngày ban hành trong metadata không thay được ngày trong Claim.
- Kiểm hạn mức trước khi gọi model, kể cả nhánh chào hỏi. Chặn đầu vào quá dài bằng số byte UTF-8 để ước lượng bảo thủ trên port thử. Chưa có tokenizer của model thật. Dùng chung cách giới hạn thời gian đọc Neo4j.
- Không ràng buộc thứ tự gọi hàm nội bộ. Ca mất active khôi phục con trỏ thử. Test kiểm thứ tự sự kiện qua HTTP và kiểm lại tin đã lưu.

### Spec Compliance

- **AC1 và AC4.** Fixture thay một khoản bằng `REPLACE`. [Ngày xét 15/01/2026](citation-as-of-live.png) trả đúng bản 05 ngày, sau thay thế trả 07 ngày. Kiểm ngày viết bằng chữ, dạng gạch nối, ngày ban hành đi kèm ngày xét và ngày sai. Nhãn của phiên bản quyết định kết quả Exact, kể cả khi khóa nội bộ gợi ý khoản khác. Nguyên văn dài hơn 1.500 ký tự không bị cắt.
- **AC2.** Số hiệu trong ngoặc và tên văn bản có chữ “và” vẫn đi Exact. Hai khoản, câu hỏi kèm yêu cầu thứ hai hoặc cần suy luận điều kiện không đi đến một kết luận ngắn.
- **AC3 và AC5.** Chặn 21 tham chiếu ngoài tập truy xuất trước khi đọc lại. Khi một trong hai Claim sai nghĩa, cả bản nháp bị loại, không phát hoặc lưu Claim nào. Thông báo từ chối cố định vẫn có thể đi qua `answer.delta`. Sai đích release hoặc `SourceFragment` lệch nguyên văn trả `UNAVAILABLE`. Không tìm thấy điều khoản trên đúng release trả `ABSTAINED`.
- **Web.** Chromium chạy nền với bản build mặc định, API và hai cơ sở dữ liệu thử. Gửi Exact với ngày trong quá khứ rồi hỏi Vector, mở phần đối chiếu và tải lại. Nội dung hai thẻ trước và sau F5 giống nhau. Không tràn ngang tại 1440×900, 820×1180, 390×844 và 320×640.

### Kết quả chạy lại

- `uv run --locked pytest -v` đạt **291/291** trong 742,81 giây. Gồm 125 API, 86 Builder, 38 CI và 42 Decision Policy. Sau khi bổ sung cách viết ngày, tên văn bản và dấu âm cách số, chạy lại `uv run --locked pytest -v tests/api/test_direct_citation.py` đạt **10/10** trong 122,32 giây.
- `pwsh -NoProfile -File deploy/test-web.ps1` đạt **221/221** trong 13 phút ở chế độ preview, gồm 34 ca chat. Đã dọn stack thử. Kiểm tra Chromium với release thử ở trên dùng bản build mặc định riêng.
- Ruff check và format, mypy strict 44 tệp, lock, xuất OpenAPI, sinh SDK, ESLint, TypeScript, Vite và Node **21/21** đạt. Vite còn hai cảnh báo chỉ thị `use client` của lucide-react. `npm audit` và `pip-audit` trên dependency khóa không báo lỗ hổng.

## Giới hạn còn lại ngoài phạm vi Ticket 11

- Dùng dữ liệu thử tổng hợp và adapter giả cho `ChatModelPort`/`EmbeddingPort`; chưa kiểm với Local LLM thật (Ticket 03/14) hay dataset thật (Ticket 12–14).
- Cấu trúc `unit_path` chính thức vẫn `TBD` (chờ nhóm B).
- Chưa nối màn hình mở chi tiết văn bản/tệp nguồn từ thẻ Citation (Ticket 32), tìm 4 kênh/RRF/PARTIAL (Ticket 16), suy luận hiệu lực phức tạp/chuyển tiếp (Ticket 17), điều kiện áp dụng/xung đột (Ticket 18), hỏi làm rõ (Ticket 19) hay Template Planner nhiều vế (Ticket 26).
- Chỉ báo trạng thái nguồn tĩnh ở thanh tiêu đề (`Chưa kết nối nguồn văn bản`) giữ nguyên tới Ticket 32/42.
