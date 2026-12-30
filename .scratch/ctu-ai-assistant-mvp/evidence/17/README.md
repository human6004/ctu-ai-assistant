# Ticket 17 · Tra đúng phiên bản khi quy định thay đổi hoặc có chuyển tiếp

26/12/2026 · [Ticket 17](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/17-hieu-luc-va-chuyen-tiep.md) · [Kiểm thử Seam 3](../../../../tests/rules/test_temporal_rules.py) · [Kiểm thử Seam 1](../../../../tests/api/test_temporal_versioning.py) · [Temporal Legal Rules](../../../../src/ctu_assistant/ai/rules.py)

Nhánh `feat/17-temporal-transition` trong worktree riêng tách từ `master` (`a9f1a12`). Phụ thuộc [08](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/08-doi-chieu-quan-he-phap-ly.md) và [11](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/11-tra-truc-tiep-co-trich-dan.md) (cùng [15](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/15-quyet-dinh-khi-thieu-can-cu.md), [16](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/16-tim-bo-sung-bon-kenh.md)) đều đã `done`. Kiểm thử chạy trên PostgreSQL 17.11 và Neo4j 5.26 Community thật qua Testcontainers. Snapshot fixture đi qua quy trình `POST /releases/jobs` → Builder `run_once` / `stage` / `verify_release` → `LEGAL_OFFICER` duyệt → `ADMIN` kích hoạt. Chỉ giả lập `ChatModelPort` và `EmbeddingPort`; không dùng dataset thật hay Local LLM thật.

## Đối chiếu nghiệm thu

1. **AC1 — Ưu tiên mốc ngày xét và bất biến với ngày phi pháp lý.**
   - Seam 3 (`test_ac1_resolve_as_of_priority`, `test_ac1_non_legal_dates_never_change_as_of_or_selected_version`) và Seam 1 (`test_ac1_as_of_priority_and_non_legal_date_invariance`): xác nhận thứ tự ưu tiên `explicit_as_of > event_date > question_date` (`resolve_as_of`, `planning.resolve_dates`).
   - Đổi hoặc nêu ngày ban hành, ngày ký, ngày ghi nhận, ngày cập nhật, ngày kích hoạt release hoặc ngày ghi kèm số hiệu văn bản không làm đổi `as_of` hay `as_of_source` lưu trên `Run` và kết quả trả về.
2. **AC2 — Sửa đổi một khoản, đánh số lại, thay thế/bãi bỏ toàn văn, hết hạn, nhiều chu kỳ tạm ngưng/tiếp tục, đính chính chưa xác minh.**
   - Seam 3 (`test_ac2_partial_amendment_and_unaffected_sibling`, `test_ac2_renumbering_keeps_unit_identity_across_labels`, `test_ac2_document_wide_replace_repeal_and_expire_without_causer`, `test_ac2_multiple_suspend_and_resume_cycles`, `test_ac2_unverified_correct_does_not_alter_validity_while_verified_correct_applies`) và Seam 1 (`test_ac2_amendment_renumbering_replace_repeal_expire_suspend_and_unverified_correct`).
   - Khoản bị sửa (`d5-k1`) trả V1 (`500.000 đồng`) ngày `15/01/2026` và V2 (`800.000 đồng`) ngày `15/02/2026`. Khoản 2 (`d5-k2`) giữ nguyên V1. Đã kiểm đánh số lại (`Điều 1` → `Điều 3` trên cùng `LegalUnit`), `REPLACE`/`REPEAL`/`EXPIRE` toàn văn, nhiều chu kỳ `SUSPEND`/`RESUME` và `CORRECT` chưa xác minh không tự đổi hiệu lực.
3. **AC3 — Từ khóa chỉ khớp phiên bản cũ kèm ghi chú khác biệt; nội dung ghép chưa xác minh trích cả khoản gốc và khoản sửa đổi.**
   - Seam 3 (`test_ac3_old_version_keyword_or_label_match_records_difference`, `test_ac3_unverified_merge_cites_original_and_amending_never_merged_draft`) và Seam 1 (`test_ac3_old_keyword_match_note_and_unverified_merge_cites_both_clauses`).
   - Câu hỏi dùng từ ngữ chỉ có ở V1 (`"hỗ trợ tập huấn"`) tại ngày `01/03/2026` vẫn tìm ra `d5-k1`, trả phiên bản V2 hiện hành (`800.000 đồng`) kèm `Citation.note` và ghi chú khác biệt phiên bản.
   - Với khoản bị `AMEND` chưa xác minh nội dung ghép (`UNVERIFIED_MERGE`), H1 bác bản nháp chỉ trích một khoản (`missing_companion_citation`) và chỉ cho qua khi trích đủ cả khoản gốc lẫn khoản sửa đổi (cả đường `exact_lookup` và `hybrid_search`), không lấy bản ghép chưa xác minh làm căn cứ.
4. **AC4 — Quy chế kèm quyết định (`PROMULGATES`), thiếu/mâu thuẫn nguồn, phạm vi `UNDETERMINED` và biên `effective_to` (TBD).**
   - Seam 3 (`test_ac4_promulgates_attached_regulation_own_inherited_and_unknown`, `test_ac4_missing_conflicting_sources_and_undetermined_scope_return_unknown`, `test_ac4_effective_to_boundary_tbd_returns_unknown_for_affected_part_only`) và Seam 1 (`test_ac4_promulgates_undetermined_scope_and_effective_to_boundary_tbd`).
   - Quy chế kèm quyết định ưu tiên hiệu lực riêng (`OWN` có `EFFECTIVE_BY`), chỉ kế thừa (`INHERITED`) khi có căn cứ `inherit_clause`, và trả `UNKNOWN` khi thiếu căn cứ hiệu lực rõ ràng (`UNKNOWN`, giữ E-02 không gán `doc_number` của quyết định ban hành lên quy chế kèm).
   - Phạm vi tác động `UNDETERMINED` (`builder/intake.py` + `builder/relations.py` vẫn ghi `plan.pending` `undetermined_scope`) trả `UNKNOWN` cho phần bị ảnh hưởng (cho phép `PARTIAL` khi có đơn vị khác `ACTIVE` độc lập). Trúng biên `effective_to` chưa chốt quy ước (TBD) trả `UNKNOWN`, giữ nguyên trạng thái TBD của E-07.
5. **AC5 — Điều khoản chuyển tiếp (`TransitionRule`), làm rõ ngày nộp hồ sơ và dùng chung quy tắc cho tra cứu độc lập.**
   - Seam 3 (`test_ac5_transition_rule_continues_old_version_and_clarifies_missing_submission_date`, `test_ac5_transition_on_repealed_document_and_conflict_or_missing_source`) và Seam 1 (`test_ac5_transition_rule_citation_clarification_and_shared_independent_lookup`).
   - Khi đủ căn cứ (`event_date=2026-03-15 < 2026-04-01` tại `as_of=2026-05-01`), H1 bác bản nháp bỏ sót điều khoản chuyển tiếp (`missing_companion_citation`, `regenerations=1`) và chỉ trả `ANSWERED` khi trích đủ cả phiên bản cũ lẫn điều khoản chuyển tiếp kèm `Citation.note` giải thích lý do.
   - Khi thiếu ngày nộp hồ sơ có thể đổi kết luận, hệ thống trả `ABSTAINED` (`abstain_reason="missing_fact"`, `policy_action="CLARIFY"`), chỉ trích điều khoản chuyển tiếp đã kiểm H1, nêu đúng dữ kiện cần làm rõ và không tự chọn phiên bản mới (`3.500.000` không xuất hiện).
   - Tra cứu độc lập `Retriever.resolve_units(...)` dùng chung `ai.rules.resolve_unit_version` và trả kết quả đồng nhất cho `TRANSITION_APPLIED`, `NEEDS_CLARIFICATION` và `UNKNOWN(effective_to_boundary_tbd)`.

## Kiểm tra giao diện Web trên Chromium

Chạy bản build mặc định (`client/dist`, `VITE_UI_PREVIEW=0`) cùng FastAPI, PostgreSQL 17.11 và Neo4j 5.26 thật có Graph Release fixture đã kích hoạt (`clock=2026-05-01`). Đăng nhập `USER`, gửi lần lượt 3 lượt hỏi: (1) từ khóa phiên bản cũ (`ANSWERED`, `as_of=01/03/2026`, `Citation.note` khác biệt phiên bản), (2) áp dụng `TransitionRule` (`ANSWERED`, 2 thẻ Citation đều có `Citation.note` và `as_of=01/05/2026`), (3) thiếu ngày nộp hồ sơ (`ABSTAINED`/`missing_fact`, 1 thẻ điều khoản chuyển tiếp có `Citation.note`, không lộ phiên bản mới), sau đó tải lại trang (`F5`).

- [Khớp từ khóa phiên bản cũ kèm ghi chú khác biệt trên Desktop](temporal-old-keyword-live-desktop.png) (1440×900)
- [Áp dụng điều khoản chuyển tiếp kèm hai thẻ căn cứ và ghi chú trên Desktop](temporal-transition-live-desktop.png) (1440×900)
- [Yêu cầu làm rõ ngày nộp hồ sơ kèm điều khoản chuyển tiếp trên Desktop](temporal-clarify-live-desktop.png) (1440×900)
- [Hội thoại sau F5 trên Desktop](temporal-reloaded-desktop.png) (1440×900)
- [Hội thoại sau F5 trên Mobile](temporal-reloaded-mobile.png) (390×844)

Ảnh đã cập nhật sau review. Chromium giữ đủ 4 ghi chú sau F5, mở được chi tiết nguồn và phiên bản. Không có lỗi trang hoặc tràn ngang ở 1440×900, 820×1180, 390×844 và 320×640. Nhãn “Chưa kết nối nguồn văn bản” trên thanh tiêu đề là chuỗi tĩnh có sẵn của AppShell và Chat. Việc kiểm chứng release dựa vào kết quả API và nội dung trích dẫn đọc lại.

## Hồi quy sau review độc lập

- `uv run --locked pytest -q tests/api/test_temporal_versioning.py tests/rules tests/ci/test_imports.py` đạt 91/91. Trong đó 22 ca Temporal Legal Rules và 8 ca API Ticket 17.
- `uv run --locked pytest -q tests/builder/test_staging.py -k "rel_effects or rel_unresolved"` đạt 2/2. Phạm vi khai báo sai hoặc vị trí không khớp không tạo tác động đã xác minh. Giữ cảnh báo PENDING trên văn bản có thể bị ảnh hưởng.
- Hồi quy AC1–AC5 bao gồm ngày không hợp lệ, ngày ban hành và ghi nhận, ngày phát sinh khác ngày nộp, phủ định và dự kiến nộp, hết hạn cấp khoản, nguồn chuyển tiếp tạm ngưng, biên trùng ngày thiếu TERMINATES, kế thừa thiếu nguồn, nhãn phiên bản tương lai, trích thiếu khoản gốc, vượt tám căn cứ và ngăn phát kết luận chưa qua H1 trên SSE.
- Ruff, mypy strict (47 tệp), khóa dependency, OpenAPI, SDK, ESLint, TypeScript, Vite và Node 21/21 đạt sau sửa.

## Lệnh và kết quả kiểm thử trước review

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

- `ruff format --check` (47 tệp), `ruff check`, `mypy --strict` (47 tệp), `uv lock --check`: **đạt**.
- `export_openapi.py`, `openapi-ts`, ESLint `--max-warnings 0`, `tsc --noEmit`, `vite build`: **đạt** (chỉ còn 2 cảnh báo `MODULE_LEVEL_DIRECTIVE` sẵn có của `lucide-react`).
- Node unit tests: **21/21 đạt**.
- Toàn bộ Pytest: **323/323 đạt** trong 13m08s (`test_temporal_rules.py` 18/18, `test_temporal_versioning.py` 5/5, cùng 300/300 kiểm thử hồi quy của API, Builder, CI, Decision Policy, Ticket 11 và Ticket 16).
- Chromium kiểm UI Ticket 17 trên bản build mặc định + PostgreSQL 17.11 + Neo4j 5.26 thật: **đạt** (phát hiện và đã sửa lỗi mất `Citation.note` của thẻ điều khoản chuyển tiếp khi thẻ đó cũng khớp tìm kiếm độc lập; bổ sung assertion hồi quy trong AC5).

## Giới hạn còn lại ngoài phạm vi Ticket 17

- Dùng fixture cô lập và adapter giả cho `ChatModelPort`/`EmbeddingPort`; chưa dùng dataset thật hay Local LLM thật (Ticket 03, 12–14).
- Quy ước biên `effective_to` giữ nguyên trạng thái `TBD` (E-07); việc nêu ngày trong mọi câu trả lời pháp lý (FR-QA-17, story 6) giữ nguyên `PROPOSED`; không tự động mã hóa điều kiện chuyển tiếp dạng tự do.
- Luồng trả lời bổ sung và tiếp tục cùng run (`CLARIFY`/resume) thuộc Ticket 19; đối chiếu đối tượng/xung đột thuộc Ticket 18; giao diện và API tra cứu văn bản độc lập dùng chung `Retriever.resolve_units` thuộc Ticket 32.
