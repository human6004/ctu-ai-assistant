# 16: Tìm thêm căn cứ theo bốn kênh và giải thích dẫn chiếu còn thiếu

Status: done

Blocked by: 08, 11, 15

Giai đoạn: P3

User story: 2, 5, 12, 13, 14, 27, 36, 113, 115

**Mục tiêu.** Cán bộ hỏi bằng thuật ngữ tiếng Việt. Khi nguồn đầu chưa đủ, Trợ lý lần theo dẫn chiếu trong release, chỉ trả phần đã kiểm và chỉ ra văn bản cần tra thêm.

**Phạm vi.** FR-QA-03, FR-QA-04, FR-QA-10, FR-QA-13, NFR-SC-02. Dùng Full-text theo F-06 và traversal một bước. Gộp RRF theo đề xuất, không chốt `k`, top-K, mẫu traversal thật hoặc giá trị Budget. Biến thể Full-text và reranker vẫn EXPERIMENTAL.

**Chủ trì và giao diện.** `ai.runtime` nối Decision Policy với `ai.retrieval` và `ai.answer` qua `start_run`. Dùng index của Builder, câu truy vấn đăng ký và allowlist có phiên bản. Cờ chỉ áp dụng cho thành phần đã triển khai.

**Seam kiểm thử.** Seam 1, đặt một căn cứ chỉ tìm được qua cụm từ và một căn cứ khác qua cạnh cho phép trong release fixture. Dùng vector ổn định, phản hồi và lỗi có kịch bản qua adapter giả. Kiểm SSE, kết quả lưu và vết kỹ thuật.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 52 kết quả và lý do |
| Backend/Domain Owner | 16 truy xuất bốn kênh và Budget |
| Integration Owner | 16 nối 15 với truy xuất, câu trả lời và SSE |
| Acceptance Owner | 16 · S1, cạn hạn mức, thiếu nguồn, PARTIAL |
| Dữ liệu và điều kiện kiểm | **Thử** · index Neo4j thật, vector và lỗi có kịch bản. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [08](08-doi-chieu-quan-he-phap-ly.md), [11](11-tra-truc-tiep-co-trich-dan.md), [15](15-quyet-dinh-khi-thieu-can-cu.md).
- Ticket phụ thuộc trực tiếp gồm [20](20-don-vi-phu-trach-va-lien-he.md), [21](21-kiem-chung-toan-bo-cau-tra-loi.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [52](52-ui-user.md).

Nối Policy của 15 vào runtime. Phân biệt PARTIAL, thiếu căn cứ và lỗi nguồn qua SSE, lịch sử và giao diện 52.

## Tiêu chí nghiệm thu

- [x] Đường tìm kết hợp dùng Exact, Vector, Full-text và Graph Traversal. Kiểm analyzer đã khai báo trên Neo4j thật, tách âm tiết, giữ dấu, không bỏ từ dừng, ưu tiên cụm từ. Không sửa nguyên văn.
- [x] Tìm trên mọi phiên bản, gộp theo `LegalUnit` bằng hạng RRF, đọc lại phiên bản tại `as_of` kèm tiêu đề, chương, điều cha, khoảng hiệu lực và đoạn nguồn. Khớp nhiều kênh không tạo trích dẫn trùng. Cạnh ngoài allowlist và Cypher tự sinh không được chạy.
- [x] Thiếu căn cứ kích hoạt tìm bổ sung có mục tiêu. Tìm được thì kiểm H1 và trả lời. Đã hết đường tìm thì chỉ nêu dẫn chiếu xác minh được, khuyên tra bản chính thức, không bịa nội dung đích.
- [x] Kiểm các ca `PARTIAL`, `ABSTAINED` với từng lý do `missing_data`, `unresolved_reference`, `insufficient_evidence` và `out_of_scope`. Lỗi nguồn bắt buộc là `UNAVAILABLE`. Trạng thái, lý do và phiên bản Decision Policy khớp kết quả lưu và vết run.
- [x] Kiểm Budget chung trước mỗi công cụ và lần suy luận, giới hạn vòng, lượt gọi, song song, độ sâu, ứng viên từng kênh, token vào/ra, sinh lại, hỏi lại và thời gian. Thử cạn hạn mức, không phát nội dung chưa kiểm. Các giá trị ngoài mặc định traversal một bước vẫn TBD.
- [x] Nếu đã có reranker, dùng `RerankerPort` giả kiểm tắt hoặc lỗi vẫn giữ RRF. Tắt biến thể Full-text trả về F-06. Không yêu cầu triển khai các thử nghiệm.

## Comments

### 25/12/2026 · Triển khai và nghiệm thu Seam 1 trên Graph Release thử (PostgreSQL + Neo4j thật)

Nhánh `feat/16-four-channel-retrieval` trong worktree riêng từ `master` (`6b9d0f8`). [Bằng chứng và ảnh nghiệm thu](../evidence/16/README.md) · [Kiểm thử Seam 1](../../../tests/api/test_hybrid_retrieval.py) · [Truy vấn và allowlist](../../../src/ctu_assistant/graph/queries.py).

- **AC1.** `ai.retrieval.Retriever.hybrid_search` chạy đủ 4 kênh Exact, Vector (`unit_vector`), Full-text (`unit_text`, F-06) và Graph Traversal 1 bước. Kiểm trên Neo4j 5.26 thật: analyzer `standard-no-stop-words` tách âm tiết, giữ dấu (`định` khớp, `dinh` 0), giữ từ dừng (`của`, `và`), `build_fulltext_query` ưu tiên cụm từ xếp `d5-k1` trên `d5-k2`, không sửa nguyên văn (`v.text == f.text`). Căn cứ chỉ tìm qua cụm từ và căn cứ chỉ tìm qua cạnh `CITES` đều truy xuất đúng.
- **AC2.** Tìm trên mọi phiên bản, gộp RRF theo `LegalUnit` (`fuse_rrf`), đọc lại phiên bản tại `as_of` kèm tiêu đề, chương (`Chương II...`), điều cha (`Điều 5...`) qua `HAS_CHILD`, khoảng hiệu lực và `SourceFragment` (chọn đúng V2 hiệu lực khi câu hỏi dùng từ ngữ bản V1 cũ). Khớp nhiều kênh không tạo trích dẫn trùng. `TRAVERSAL_ALLOWLIST` phiên bản `1` chỉ cho phép `CITES`, `BASED_ON`, `GUIDES`, `PROMULGATES`, `EFFECT_TARGET` bằng Cypher tĩnh; cạnh `UNCLASSIFIED` không bị duyệt và truyền cạnh ngoài allowlist hoặc chuỗi tiêm Cypher bị từ chối.
- **AC3.** Nối Decision Policy v1 (`ai.rules.decide`) vào `ai.runtime`. Khi vòng đầu thiếu căn cứ, `RETRIEVE_MORE` kích hoạt `targeted_retrieve`, tìm được `d8-k1` thì kiểm H1 và trả `ANSWERED` kèm Citation. Khi hết đường tìm với `ExternalReference` (`MISSING_DOCUMENT`/`UNRESOLVED`), hệ thống chỉ nêu dẫn chiếu đã xác minh từ Neo4j và khuyên tra bản chính thức, chặn hoàn toàn văn bản gap chưa kiểm do LLM sinh.
- **AC4.** Migration `010_hybrid_retrieval.sql` mở trạng thái `PARTIAL` cùng `policy_version`, `policy_action` và vết kỹ thuật `trace` trên `app.runs` (không lưu câu hỏi, câu trả lời hay nguyên văn). Kiểm đủ `PARTIAL` (`missing_data`, `unresolved_reference`), `ABSTAINED` (`missing_data`, `unresolved_reference`, `insufficient_evidence`, `out_of_scope`) và `UNAVAILABLE` (`source_unavailable`); khớp giữa SSE `run.completed`, `GET /conversations/{id}/messages`, `GET /runs/{run_id}` và UI 52 (`Chat.tsx`, `AnswerParts.tsx`).
- **AC5.** `Budget` chung kiểm trước mỗi công cụ, traversal và lần gọi mô hình cho đủ 10 nhóm giới hạn (`max_iterations`, `max_tool_calls`, `max_model_calls`, `max_parallel_tasks`, `max_graph_depth=1`, `max_candidates_per_channel`, `max_context_tokens`, `max_output_tokens`, `max_regenerations`, `max_clarify_per_turn`, `deadline_ms`); cạn hạn mức dừng sạch, ghi `trace.budget_exhausted`, không phát nội dung chưa kiểm. Các giá trị ngoài mặc định traversal 1 bước vẫn `TBD`.
- **AC6.** Bổ sung `RerankerPort` và `RetrievalConfig`: tắt hoặc lỗi reranker giữ nguyên thứ tự RRF (`reranker_fallback=True`); tắt biến thể Full-text trả về F-06 (`fulltext_variant="f06"`).

**Đạt 6/6 AC trong phạm vi dữ liệu thử.** `test_hybrid_retrieval.py` 6/6, `test_direct_citation.py` 10/10, `test_identity.py` 58/58, toàn bộ `pytest` 297/297 (296/297 + chạy lại `test_identity.py` 58/58 sau cập nhật ảnh chụp cột bảng `app.runs` cho migration `010`). `ruff format --check`, `ruff check`, `mypy --strict` (45 tệp), `uv lock --check`, OpenAPI/SDK, ESLint, `tsc`, `vite build`, Node unit tests 21/21 đạt. Playwright hồi quy `chat.spec.ts` + `production04.spec.ts` trên Compose thử (`VITE_UI_PREVIEW=0`) đạt 36/36. Kiểm tra Chromium thực tế bản build mặc định với PostgreSQL + Neo4j thật đạt (`ANSWERED` kèm Chương/Điều cha, `PARTIAL` `missing_data`, `ABSTAINED` `unresolved_reference`, khớp sau F5, 4 kích thước 1440/820/390/320 px không tràn ngang). Chưa dùng dataset thật hay model local; giữ nguyên các thay đổi ngoài phạm vi ở worktree gốc.

### 26/12/2026 · Review độc lập và sửa lỗi theo TDD

- **Standards Review.** Chặn `address_template` chạy lên dữ liệu nguồn của `ExternalReference` (chỉ áp dụng cho câu khuyên cố định), tách định danh duy nhất cho `gap` trước khi đưa vào `Decision Policy`, thêm kiểm tra biên đầu vào cho `BudgetConfig`, chặn chu trình `HAS_CHILD` nhiều nút trong `builder/plan.py`, bỏ trường/mã chết (`matched_old_version`, trường thừa trên `Budget`) và gom mã lặp ở `runtime.py`/`planning.py`. Review lại đạt 0 lỗi chặn.
- **Spec Compliance Review.** Sửa lệch `status="ABSTAINED"` với `policy_action="PARTIAL"` khi bản nháp nhiều Claim rớt H1; chặn `_build_gap_note` phát `ExternalReference` không khớp lý do; sửa `Budget.retrievals_remaining`/`clarifications_remaining` theo `deadline_ms` và `exhausted_reason`, sửa phân loại `TimeoutError` khi chạm `deadline_ms` và ghi đủ `trace.budget_exhausted` cho `max_iterations`/`max_model_calls`; khử trùng đích trong `traverse_one_hop` trước `LIMIT`, bổ sung `GUIDES` tới `LegalUnit` và `EFFECT_TARGET` cấp `LegalDocument`, mở rộng ngữ cảnh cha 4 tầng (`Chương → Điều → Khoản → Điểm`), chạy Vector trong `targeted_retrieve` khi Exact chưa có đơn vị mới và chuẩn hóa `tried_targets`.
- **Kiểm chứng lại.** Bổ sung 3 nhóm regression test (`test_hybrid_retrieval.py` 9/9), toàn bộ `pytest` đạt **300/300** (gồm hồi quy Ticket 11 `test_direct_citation.py` 10/10), `ruff check`, `ruff format --check`, `mypy --strict` (45 tệp), `uv lock --check`, OpenAPI/SDK, ESLint, `tsc`, `vite build`, Node unit tests 21/21 đạt. [Bằng chứng sau review](../evidence/16/README.md#kiểm-lại-sau-review-độc-lập).
