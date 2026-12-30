# Ticket 16 · Tìm thêm căn cứ theo bốn kênh và giải thích dẫn chiếu còn thiếu

25/12/2026 · [Ticket 16](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/16-tim-bo-sung-bon-kenh.md) · [Kiểm thử Seam 1](../../../../tests/api/test_hybrid_retrieval.py) · [Mẫu truy vấn và allowlist](../../../../src/ctu_assistant/graph/queries.py)

Nhánh `feat/16-four-channel-retrieval` trong worktree riêng tách từ `master` (`6b9d0f8`). Phụ thuộc [08](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/08-doi-chieu-quan-he-phap-ly.md), [11](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/11-tra-truc-tiep-co-trich-dan.md), [15](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/15-quyet-dinh-khi-thieu-can-cu.md) đều đã `done`. Kiểm thử chạy trên PostgreSQL 17.11 và Neo4j 5.26 Community thật qua Testcontainers. Snapshot fixture đi qua quy trình `POST /releases/jobs` → Builder `run_once` / `stage` / `verify_release` → `LEGAL_OFFICER` duyệt → `ADMIN` kích hoạt. Chỉ giả lập `ChatModelPort`, `EmbeddingPort` và `RerankerPort`; không dùng dataset thật hay Local LLM thật.

## Đối chiếu nghiệm thu

1. **AC1 — Bốn kênh Exact, Vector, Full-text (F-06) và Graph Traversal.**
   - `test_ac1_fulltext_f06_phrase_priority_diacritics_stopwords_and_traversal_channel`: kiểm trực tiếp index `unit_text` trên Neo4j thật khai báo analyzer `standard-no-stop-words` (tách âm tiết, giữ dấu: `"định"` khớp còn `"dinh"` trả 0; giữ từ dừng `"của"`, `"và"`; ưu tiên cụm từ `"định mức giờ chuẩn"` xếp `d5-k1` hạng #1 trên ca rải âm tiết `d5-k2`). Nguyên văn `v.text` không bị sửa (`v.text == f.text`).
   - Đặt căn cứ `d5-k1` có vector trực giao với truy vấn nên chỉ tìm được qua cụm từ Full-text; đặt căn cứ `d8-k1` có vector trực giao và không trùng từ vựng nên chỉ truy tới được qua cạnh cho phép `CITES` từ `d5-k3`. Cạnh `UNCLASSIFIED` nối tới `D3` không bị duyệt.
2. **AC2 — Tìm mọi phiên bản, gộp RRF theo `LegalUnit`, đọc lại tại `as_of` kèm ngữ cảnh cha, không trùng trích dẫn, allowlist có phiên bản.**
   - `test_ac2_two_step_temporal_rrf_dedup_and_allowlist_enforcement`: câu hỏi dùng từ ngữ của phiên bản V1 đã hết hiệu lực (`"phụ cấp thu hút đặc thù"`) kèm `01/2026/QĐ-ĐHCT` tại ngày `01/03/2026` tìm trên mọi phiên bản, gộp RRF theo `LegalUnit` (`fuse_rrf`), đọc lại phiên bản V2 hiệu lực (`1.800.000 đồng`, `valid_from=2026-02-01`) kèm tiêu đề văn bản, chương (`Chương II...`), điều cha (`Điều 5...`) qua `HAS_CHILD`, khoảng hiệu lực và `SourceFragment`.
   - Khớp đồng thời nhiều kênh (`exact`, `fulltext`, `vector`) chỉ tạo một `EvidenceItem` và một `Citation`. `TRAVERSAL_ALLOWLIST` phiên bản `"1"` (`CITES`, `BASED_ON`, `GUIDES`, `PROMULGATES`, `EFFECT_TARGET`) chạy Cypher tĩnh đã đăng ký; truyền `UNCLASSIFIED` hoặc chuỗi tiêm Cypher bị từ chối bằng `ValueError` trước khi chạm Neo4j.
3. **AC3 — Tìm bổ sung có mục tiêu, kiểm H1, giải thích dẫn chiếu còn thiếu không bịa nội dung.**
   - `test_ac3_targeted_retrieve_more_h1_answer_and_verified_missing_reference`: giới hạn vòng 1 `rrf_top_k=1` chỉ đưa `d5-k3` vào ngữ cảnh → Decision Policy trả `RETRIEVE_MORE` → chạy tìm bổ sung có mục tiêu (`retrieval_iterations=1`, hai đợt `progress(retrieving)` trước `answer.delta`), lấy được `d8-k1`, kiểm H1 và trả `ANSWERED` kèm Citation đúng nguồn.
   - Khi hết đường tìm với văn bản dẫn chiếu chưa có trong release (`ExternalReference` `MISSING_DOCUMENT`), hệ thống chỉ nêu dẫn chiếu đã xác minh từ đồ thị (`Khoản 1 Điều 6`, `01/2026/QĐ-ĐHCT`, `Điều 10`, `99/2025/NĐ-CP`) và khuyên tra bản chính thức; nội dung bịa từ `gap.description` của LLM bị chặn hoàn toàn.
4. **AC4 — `PARTIAL`, đủ bốn lý do `ABSTAINED`, `UNAVAILABLE` và nhất quán kết quả lưu + vết run.**
   - `test_ac4_partial_abstained_reasons_unavailable_and_trace_consistency`: kiểm đủ `PARTIAL` (`missing_data`, `unresolved_reference`), `ABSTAINED` (`missing_data`, `unresolved_reference`, `insufficient_evidence`, `out_of_scope`) và `UNAVAILABLE` (`source_unavailable`).
   - Trạng thái, `abstain_reason`, `policy_version="1"` và `policy_action` khớp giữa SSE `run.completed`, `GET /conversations/{id}/messages` và `GET /runs/{run_id}`. Kiểm trực tiếp `app.runs` (migration `010_hybrid_retrieval.sql`): vết kỹ thuật `trace` không chứa câu hỏi, câu trả lời, nguyên văn hay chuỗi lỗi nội bộ.
5. **AC5 — Budget chung trước mỗi công cụ và lần suy luận, không phát nội dung chưa kiểm.**
   - `test_ac5_shared_budget_all_bounds_and_no_unverified_leak`: kiểm đủ 10 nhóm giới hạn (`max_iterations`, `max_tool_calls`, `max_model_calls`, `max_parallel_tasks`, `max_graph_depth=1` mặc định, `max_candidates_per_channel`, `max_context_tokens` trước Router lẫn Generator, `max_output_tokens`, `max_regenerations`, `max_clarify_per_turn`, `deadline_ms`). Khi cạn hạn mức dừng sạch, ghi `trace.budget_exhausted` và không lộ bản nháp chưa kiểm. Các giá trị ngoài mặc định traversal 1 bước giữ TBD.
6. **AC6 — Cờ thử nghiệm `RerankerPort` và biến thể Full-text.**
   - `test_ac6_reranker_port_fallback_and_fulltext_variant_toggle`: `reranker_enabled=False` không gọi `RerankerPort` và giữ thứ tự RRF; `reranker_enabled=True` lỗi giữ nguyên thứ tự RRF (`reranker_fallback=True`); `reranker_enabled=True` hợp lệ sắp lại thứ tự (`reranker_used=True`). Tắt biến thể Full-text (`RetrievalConfig()` mặc định) trả về F-06 (`fulltext_variant="f06"`).

## Kiểm tra giao diện Web trên Chromium

Chạy bản build mặc định (`client/dist`, `VITE_UI_PREVIEW=0`) cùng FastAPI, PostgreSQL 17.11 và Neo4j 5.26 thật có Graph Release fixture đã kích hoạt. Đăng nhập `USER`, gửi lần lượt 3 lượt hỏi: (1) cụm từ Full-text kèm ngữ cảnh cha (`ANSWERED`), (2) `PARTIAL` (`missing_data` kèm Citation và dẫn chiếu `99/2025/NĐ-CP`), (3) `ABSTAINED` (`unresolved_reference`), rồi tải lại trang (`F5`).

- [Thẻ Citation trực tiếp kèm Chương và Điều cha trên Desktop](hybrid-citation-live-desktop.png) (1440×900)
- [Kết quả PARTIAL kèm nhãn lý do và dẫn chiếu thiếu trực tiếp](partial-missing-data-live.png) (1440×900)
- [Hội thoại sau F5 trên Desktop](hybrid-partial-reloaded-desktop.png) (1440×900)
- [Hội thoại sau F5 trên Mobile](hybrid-partial-reloaded-mobile.png) (390×844)

Kết quả: `{"ok":true,"cards":2,"viewports":["1440x900","820x1180","390x844","320x640"]}`. Khớp trước và sau F5, 0 lỗi trang, 0 thẻ `<a>`/`<img>`/`<script>` trong khung tin nhắn, không tràn ngang ở bốn kích thước.

## Lệnh và kết quả kiểm thử

```powershell
uv run --locked ruff format --check src tests
uv run --locked ruff check src tests
uv run --locked mypy src tests
uv run --locked uv lock --check
uv run --locked python src/export_openapi.py
npm --prefix client run generate
npm --prefix client run lint
npm --prefix client run build
node --test client/tests/*.unit.ts client/tests/*.test.ts
uv run --locked pytest -v
```

- `ruff format --check` (45 tệp), `ruff check`, `mypy --strict` (45 tệp), `uv lock --check`: **đạt**.
- `export_openapi.py`, `openapi-ts`, ESLint `--max-warnings 0`, `tsc --noEmit`, `vite build`: **đạt** (còn 2 cảnh báo `MODULE_LEVEL_DIRECTIVE` sẵn có của `lucide-react`).
- Node unit tests: **21/21 đạt**.
- Pytest: **297/297 đạt** (`test_hybrid_retrieval.py` 6/6, `test_direct_citation.py` 10/10, `test_identity.py` 58/58 sau cập nhật ảnh chụp cột bảng `app.runs` cho migration `010`, các bộ API/Builder/CI/Decision Policy còn lại 223/223; chạy toàn bộ 296/297 rồi chạy lại `test_identity.py` 58/58 đạt).
- Playwright hồi quy trên Compose thử (`VITE_UI_PREVIEW=0`, cổng 9443): **36/36 đạt** trong 1,5 phút (`chat.spec.ts` 34/34 + `production04.spec.ts` 2/2). Đã dọn sạch container, volume, secrets và image thử.
- Chromium kiểm UI Ticket 16 trên PostgreSQL + Neo4j thật: **đạt**.

## Giới hạn còn lại ngoài phạm vi Ticket 16

- Dùng fixture cô lập và adapter giả cho `ChatModelPort`/`EmbeddingPort`/`RerankerPort`; chưa dùng dataset thật hay Local LLM thật (Ticket 03, 12–14).
- Các giá trị `k`, top-K, Budget (ngoài mặc định traversal 1 bước) và biến thể Full-text / reranker giữ nguyên trạng thái `PROPOSED`/`TBD`/`EXPERIMENTAL`.
- Hỏi làm rõ tương tác `CLARIFY`/resume (Ticket 19), hiệu lực chuyển tiếp sâu (Ticket 17), đối tượng/xung đột (Ticket 18), hướng dẫn đơn vị liên hệ (Ticket 20) và Template Planner nhiều vế (Ticket 26) thuộc các ticket tiếp theo.

## Kiểm lại sau review độc lập

- Sửa theo TDD các lỗi phát hiện qua Standards Review và Spec Compliance Review: đồng bộ `policy_action="ABSTAIN"` khi bản nháp nhiều Claim rớt H1, không phát `ExternalReference` sai lý do, không áp dụng `address_template` lên dữ liệu nguồn, định danh riêng cho `gap` trong `PolicySignals`, kiểm tra biên `BudgetConfig`, xét `deadline_ms`/`exhausted_reason` trong `retrievals_remaining`/`clarifications_remaining`, phân loại chính xác `TimeoutError` theo `deadline_ms`, ghi `trace.budget_exhausted` cho `max_iterations`/`max_model_calls`, khử trùng đích trước `LIMIT` và bổ sung `GUIDES -> LegalUnit` + `EFFECT_TARGET` cấp `LegalDocument` trong `traverse_one_hop`, mở rộng phân cấp cha 4 tầng (`Chương → Điều → Khoản → Điểm`), chặn chu trình `HAS_CHILD`, chạy Vector trong `targeted_retrieve` khi Exact chưa có đơn vị mới, chuẩn hóa `tried_targets`, dọn mã chết và lặp mã.
- Kết quả chạy lại đầy đủ sau bản sửa cuối: `ruff check`, `ruff format --check`, `mypy --strict` (45 tệp), `uv lock --check`, OpenAPI/SDK, ESLint `--max-warnings 0`, `tsc --noEmit`, `vite build`, Node unit tests **21/21**, và toàn bộ `uv run --locked pytest -v` **300/300** (gồm `test_hybrid_retrieval.py` **9/9** và `test_direct_citation.py` **10/10**).
