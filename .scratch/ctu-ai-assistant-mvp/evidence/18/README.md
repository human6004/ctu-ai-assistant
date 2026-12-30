# Ticket 18 · Đối chiếu đối tượng và phân biệt quy định chung, riêng, xung đột

26/12/2026 · [Ticket 18](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/18-doi-tuong-va-xung-dot.md) · [Kiểm thử Seam 3](../../../../tests/rules/test_applicability_and_conflict.py) · [Kiểm thử Seam 1](../../../../tests/api/test_applicability_conflict.py) · [Applicability & Conflict Rules](../../../../src/ctu_assistant/ai/rules.py)

Nhánh `feat/18-subject-and-conflict` trong worktree riêng tách từ `master` (`50254f2`). Phụ thuộc cứng [15](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/15-quyet-dinh-khi-thieu-can-cu.md) và [17](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/17-hieu-luc-va-chuyen-tiep.md) cùng ngữ cảnh tài khoản phiên thật từ [29](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/29-cap-va-quan-ly-tai-khoan.md) đều đã `done`. Kiểm thử tích hợp chạy trên PostgreSQL 17.11 và Neo4j 5.26 Community thật qua Testcontainers. Snapshot fixture đi qua quy trình `POST /releases/jobs` → Builder `run_once` / `stage` / `verify_release` → `LEGAL_OFFICER` duyệt → `ADMIN` kích hoạt. Tài khoản thử được cấp thật qua `POST /api/v1/admin/users` (Ticket 29), không tiêm hồ sơ từ client. Chỉ giả lập `ChatModelPort` (cố tình gợi ý chọn sai quy định ở từng tình huống) và `EmbeddingPort`; không dùng dataset thật hay Local LLM thật.

## Đối chiếu nghiệm thu

1. **AC1 — Ưu tiên đối tượng nêu rõ, giả định áp dụng, không đồng nhất `Subject` với vai trò phần mềm, không dùng hồ sơ/memory làm căn cứ.**
   - Seam 3 (`test_ac1_question_subject_overrides_profile_and_records_assumptions_only_when_used`, `test_ac1_software_role_never_equated_to_subject_and_account_only_unit_not_legal_org`, `test_edge_cases_contradicting_question_clears_stale_profile_and_unknown_blocks_silent_winner`) và Seam 1 (`test_s1_two_accounts_isolation_assumptions_colleague_override_and_adr0002`, `test_s1_conditions_clarify_materiality_freetext_and_account_only_unit`).
   - Thứ tự ưu tiên `question > state > short_term_memory > long_term_memory > profile`; khi câu hỏi nêu hỏi thay đồng nghiệp (`asking_for_other=True`) hoặc nêu đối tượng/đơn vị mâu thuẫn với hồ sơ, gợi ý hồ sơ và LTM bị loại bỏ hoàn toàn.
   - Khi gợi ý hồ sơ/memory có ảnh hưởng đến kết luận, câu trả lời nêu rõ khối `Giả định áp dụng (lấy từ hồ sơ tài khoản, không phải căn cứ pháp lý)` và ghi `used_assumption_sources` vào `RunTrace` (không ghi PII). Khi hỏi thay đồng nghiệp và đã nêu đủ đối tượng/đơn vị, không nêu giả định hồ sơ của chủ tài khoản.
   - Vai trò phần mềm (`USER`, `LEGAL_OFFICER`, `ADMIN`) không bao giờ được ánh xạ sang `Subject`. Đơn vị tự nhập chỉ lưu ở `app.account_units` (`account_only=True`, `org_id=None`, B-08) không bao giờ được dùng làm `org_id` pháp lý. Client cố tiêm `user_context` vào `POST /conversations/{id}/messages` bị từ chối `422`.
2. **AC2 — Kiểm nhiều nhóm đối tượng, đơn vị, điều kiện tại phiên bản đang xét với logic 3 giá trị (`SATISFIED`/`NOT_SATISFIED`/`UNKNOWN`) và materiality của hỏi lại.**
   - Seam 3 (`test_ac2_multi_group_subjects_org_hierarchy_and_conditions_three_valued_logic`, `test_ac2_unverified_or_unencoded_free_text_never_guesses_or_clarifies_unsourced`, `test_ac4_ac5_newer_same_authority_contradictory_rules_and_version_specific_subjects`) và Seam 1 (`test_s1_conditions_clarify_materiality_freetext_and_account_only_unit`).
   - Đánh giá đồng thời nhiều chiều `Subject` (`occupation`, `employment`, `title`, `position`), quan hệ `Organization` theo cây `BELONGS_TO` có xét hiệu lực và biên `effective_to` (TBD → `UNKNOWN`), và `ConditionExpr` (`AllOf`/`AnyOf`/`Exclude`).
   - Nhãn chưa xác minh, điều kiện tự do chưa mã hóa có cấu trúc (`FREETEXT_COND`, giữ nhãn `EXPERIMENTAL`) hoặc thiếu dữ kiện đều trả `UNKNOWN`, không suy đoán. Chỉ trả `ABSTAINED` (`abstain_reason="missing_fact"`, `policy_action="CLARIFY"`) kèm căn cứ đã kiểm H1 khi dữ kiện thiếu có thể đổi kết luận (không hỏi lại khi vế khác đã `NOT_SATISFIED` hoặc điều kiện chưa có cấu trúc/nguồn).
3. **AC3 — Ưu tiên quy định riêng phù hợp, giữ quy định chung CTU, `audience` chỉ là gợi ý và mọi tài khoản đăng nhập đều tra được mọi văn bản đã phát hành theo ADR-0002.**
   - Seam 3 (`test_ac3_prioritizes_unit_specific_while_keeping_general_ctu_and_audience_is_hint_only`) và Seam 1 (`test_s1_two_accounts_isolation_assumptions_colleague_override_and_adr0002`).
   - Với hai quy định bổ sung của Khoa CNTT (`300.000`) và CTU (`500.000`), quy định riêng của đơn vị được xếp ưu tiên trình bày cùng quy định chung CTU; cả hai đều được trích dẫn và giải thích rõ phạm vi (`Phân biệt cấp quy định`).
   - `audience` (ví dụ `["Sinh viên"]`) không loại văn bản khỏi truy xuất hay áp dụng; `user_context` không bao giờ lọc truy xuất. Tài khoản Khoa Kinh tế (`LEGAL_OFFICER`) vẫn tra được quy định của Khoa CNTT khi hỏi về Khoa CNTT theo ADR-0002; cách ly hội thoại chéo tài khoản trả `404`.
4. **AC4 — Phân biệt quy định bổ sung với xung đột; chỉ chọn khi đủ căn cứ hiệu lực, chuyển tiếp, phạm vi, thẩm quyền, phân cấp và quy tắc suy luận có nguồn, phiên bản, release.**
   - Seam 3 (`test_ac4_distinguishes_complementary_vs_conflict_and_selects_only_with_verified_rule`, `test_ac5_same_situation_table_varying_subject_date_and_authority`, `test_ac4_ac5_newer_same_authority_contradictory_rules_and_version_specific_subjects`) và Seam 1 (`test_s1_verified_precedence_rule_vs_unresolved_conflict_and_partial_with_bad_adapter`).
   - Bổ sung (`COMPLEMENTS` hoặc khác `norm_aspect`) cùng áp dụng mà không đánh dấu xung đột. Mâu thuẫn cùng `(topic, norm_aspect)` chỉ được chọn khi có `PrecedenceRule` đã xác minh (`verified=True`), đang hiệu lực tại `as_of`, thuộc đúng `release_id`, có nguồn điều khoản đang hiệu lực, văn bản đủ thẩm quyền đã xác minh và đủ căn cứ `DELEGATED_BY` khi quy tắc yêu cầu phân cấp.
   - H1 (`ai/answer.py` `verify_draft`) bác bản nháp chọn quy định bị thay thế (`superseded_regulation`) và bác bản nháp bỏ sót nguồn quy tắc suy luận/phân cấp (`missing_companion_citation`). Kết quả `ANSWERED` nêu rõ `rule_id`, `rule_version`, `release_id`, trích đủ căn cứ và lưu `reasoning_rule_ids` trong `RunTrace`.
5. **AC5 — Thiếu quy tắc đã xác minh thì không mặc định bản mới, bản riêng hay cấp tổ chức cao hơn thắng; cảnh báo và giữ phần độc lập (`PARTIAL/conflict`) hoặc `ABSTAINED/conflict`, hướng dẫn liên hệ theo 20.**
   - Seam 3 (`test_ac5_same_situation_table_varying_subject_date_and_authority`, `test_ac5_higher_org_level_not_legal_hierarchy_and_conflict_handoff_to_decision_policy`) và Seam 1 (`test_s1_verified_precedence_rule_vs_unresolved_conflict_and_partial_with_bad_adapter`).
   - Kiểm bảng cùng tình huống thay đổi đối tượng, đơn vị, ngày (`as_of` trước hiệu lực quy tắc hoặc trúng biên `effective_to` TBD `30/06/2026`), thẩm quyền, phân cấp, sai `release_id`, quy tắc chưa xác minh hoặc mâu thuẫn hai quy tắc: không bao giờ tự chọn quy định mới hơn, quy định riêng hay cấp tổ chức cao hơn.
   - Khi adapter giả cố chọn quy định mâu thuẫn (`3.500.000` không có quy tắc xác minh), H1 chặn mọi lượt (`conflicted_regulation`):
     - Nếu toàn bộ câu hỏi bị xung đột → trả `ABSTAINED` (`abstain_reason="conflict"`, `policy_action="ABSTAIN"`, `claims=[]`), nêu cả hai nguồn mâu thuẫn đã kiểm H1, cảnh báo không mặc định và hướng dẫn liên hệ đơn vị có thẩm quyền (giữ đúng quy tắc không suy đoán đầu mối của Ticket 20).
     - Nếu có phần độc lập đã kiểm (`in ấn giáo trình`, `200.000`) → trả `PARTIAL` (`abstain_reason="conflict"`, `policy_action="PARTIAL"`), chỉ giữ nhận định độc lập `c-print` cùng cảnh báo xung đột và các trích dẫn nguồn mâu thuẫn.

## Bằng chứng Seam 3

- File: [tests/rules/test_applicability_and_conflict.py](../../../../tests/rules/test_applicability_and_conflict.py) (**29/29 đạt**, gồm bảng tham số hóa 11 biến thể cùng tình huống `test_ac5_same_situation_table_varying_subject_date_and_authority`, phủ định đối tượng/đơn vị, giả định trên `UNKNOWN`/`CLARIFY`, loại `INACTIVE` khỏi `unknown`, và kiểm an toàn `format_scope_and_precedence_notes`) và [tests/rules/test_precedence_safety.py](../../../../tests/rules/test_precedence_safety.py) (**19/19 đạt**, gồm kiểm chứng thẩm quyền, phân cấp, chu trình ưu tiên, `legal_rank` VBQPPL và biên `effective_to` TBD) — tổng **48/48 đạt**.
- Tích hợp Builder (staging + pending): [tests/builder/test_staging.py](../../../../tests/builder/test_staging.py) (`test_rel_precedence_delegation_and_org_hierarchy`) — **1/1 đạt**, xác nhận `BELONGS_TO`, `DELEGATED_BY`, `COMPLEMENTS`, `PrecedenceRule` đã xác minh ghi đúng vào đồ thị kèm `SOURCED_FROM`, còn `PrecedenceRule` chưa xác minh, `delegation` thiếu vế/đích và `condition_expr` thiếu nguyên văn bị chặn vào `plan.pending` (`unverified_precedence_rule`, `unverified_delegation`, `unverified_application` + `application_pending=True`).

## Bằng chứng Seam 1 (bắt buộc — Phương án B)

- File: [tests/api/test_applicability_conflict.py](../../../../tests/api/test_applicability_conflict.py) (**5/5 đạt**), [tests/api/test_applicability_metadata.py](../../../../tests/api/test_applicability_metadata.py) (**4/4 đạt**) và [tests/api/test_conflict_h1.py](../../../../tests/api/test_conflict_h1.py) (**6/6 đạt**) — tổng **15/15 đạt** trên PostgreSQL 17.11 + Neo4j 5.26 Community thật:
  - Tạo 3 tài khoản thật qua Ticket 29 (`POST /api/v1/admin/users`): Account A (`user_cntt@example.org`, `USER`, `Khoa Công nghệ Thông tin`, `Viên chức giảng dạy`), Account B (`officer_kt@example.org`, `LEGAL_OFFICER`, `Khoa Kinh tế`, `Chuyên viên`), Account C (`user_local@example.org`, `USER`, đơn vị tự nhập chưa xác minh `account_only=True`).
  - Xác nhận cùng câu hỏi trả kết quả riêng theo hồ sơ thật do Backend tạo từ phiên (không nhận `user_context` từ client — `422`), cập nhật hồ sơ `PATCH /me/preferences`, cách ly hội thoại chéo tài khoản (`404`), hỏi thay đồng nghiệp ghi đè hồ sơ (kèm trường hợp thiếu đơn vị → `CLARIFY`), tra cứu chéo đơn vị theo ADR-0002, logic 3 giá trị/materiality/free-text (cờ `structured_conditions_enabled=False` mặc định), fail-closed khi `targeted_retrieve` chạm `application_pending`/`UNKNOWN` hoặc thiếu kiểm chứng thẩm quyền/verifier, và chặn adapter giả gợi ý chọn sai quy định trên cả `ANSWERED` (xung đột có quy tắc + phân cấp), `PARTIAL/conflict` và `ABSTAINED/conflict` (ẩn trích dẫn chưa kiểm khi hết budget).

## Kiểm tra giao diện Web trên Chromium

Chạy bản build mặc định (`client/dist`, `VITE_UI_PREVIEW=0`) qua HTTPS tự ký (`https://localhost:18443`, dùng cookie `__Host-ctu` thật) cùng FastAPI, PostgreSQL 17.11 và Neo4j 5.26 thật có Graph Release fixture đã kích hoạt (`clock=2026-03-15`). Đăng nhập Account A (`user_cntt@example.org`), đồng ý điều khoản và gửi lần lượt 5 lượt hỏi: (1) tự hỏi có `Giả định áp dụng` + bổ sung CNTT & CTU, (2) hỏi thay đồng nghiệp tại Khoa Kinh tế (ghi đè hồ sơ, không nêu giả định chủ tài khoản), (3) xung đột được giải quyết bằng `pr-deleg-ctu` + `release_id` + phân cấp, (4) `PARTIAL/conflict` giữ phần độc lập và cảnh báo xung đột, (5) `ABSTAINED/conflict` kèm cảnh báo và 2 căn cứ mâu thuẫn; sau đó tải lại trang (`F5`), mở `Đối chiếu nguồn và phiên bản` và kiểm responsive ở 4 kích thước (`1440×900`, `820×1180`, `390×844`, `320×640`).

- [Tự hỏi với giả định từ hồ sơ tài khoản và bổ sung đơn vị/CTU (Desktop)](profile-assumption-desktop.png) (1440×900)
- [Hỏi thay đồng nghiệp Khoa Kinh tế ghi đè hồ sơ chủ tài khoản (Desktop)](colleague-override-desktop.png) (1440×900)
- [Chọn quy định áp dụng theo PrecedenceRule đã xác minh và phân cấp (Desktop)](resolved-conflict-desktop.png) (1440×900)
- [Trả lời một phần khi có phần độc lập và phần xung đột (Desktop)](partial-conflict-desktop.png) (1440×900)
- [Từ chối kết luận khi xung đột thiếu quy tắc xác minh (Desktop)](conflict-abstained-desktop.png) (1440×900)
- [Đọc lại hội thoại sau F5 và mở chi tiết nguồn/phiên bản (Desktop)](reloaded-desktop.png) (1440×900)
- [Đọc lại hội thoại sau F5 trên Mobile](reloaded-mobile.png) (390×844)

Kết quả Chromium: **UI_CHECK_OK (exit 0)**, 0 lỗi trang (`pageerror`), 0 lỗi console sau đăng nhập, 0 tràn ngang trên cả 4 kích thước (`1440`, `820`, `390`, `320` px), nhãn trạng thái `PARTIAL/conflict` và `ABSTAINED/conflict` cùng thẻ trích dẫn giữ nguyên sau F5.

## Lệnh và kết quả kiểm thử

```powershell
uv run --locked ruff format --check src tests
uv run --locked ruff check src tests
uv run --locked mypy src tests
uv lock --check --offline
uv run --locked python src/export_openapi.py
npm --prefix client run generate
npm --prefix client run lint
npm --prefix client run build
node --test client/tests/*.unit.ts client/tests/*.test.ts
uv run --locked pytest -q
```

- `ruff format --check` (**52** tệp), `ruff check`, `mypy --strict` (**52** tệp), `uv lock --check --offline`: **đạt**.
- `export_openapi.py`, `openapi-ts`, ESLint `--max-warnings 0`, `tsc --noEmit`, `vite build`: **đạt** (chỉ còn 2 cảnh báo `MODULE_LEVEL_DIRECTIVE` sẵn có của `lucide-react`).
- Node unit tests: **21/21 đạt**.
- Pytest toàn bộ **394/394 đạt** (`tests/rules/test_applicability_and_conflict.py` **29/29**, `tests/rules/test_precedence_safety.py` **19/19**, `tests/api/test_applicability_conflict.py` **5/5**, `tests/api/test_applicability_metadata.py` **4/4**, `tests/api/test_conflict_h1.py` **6/6**, `test_rel_precedence_delegation_and_org_hierarchy` **1/1**, cùng toàn bộ hồi quy Builder, Decision Policy, Temporal Legal Rules, Identity/Accounts 29, Conversations/04, Direct Citation 11, Hybrid Retrieval 16, Temporal Versioning 17 và CI).
- Chromium UI verification trên `client/dist` + PostgreSQL 17.11 + Neo4j 5.26 thật: **đạt (exit 0)**.

## Giới hạn còn lại ngoài phạm vi Ticket 18

- Chỉ dùng snapshot fixture và adapter giả cho `ChatModelPort`/`EmbeddingPort`; chưa chạm dataset thật hay Local LLM thật (Ticket 03, 12–14, 50).
- Mã hóa điều kiện có cấu trúc và đối chiếu điều kiện tự do bằng LLM giữ nguyên trạng thái `EXPERIMENTAL`; điều kiện tự do chưa mã hóa trả `UNKNOWN` (không suy đoán).
- Quy ước biên `effective_to` giữ nguyên `TBD` (E-07); quy tắc suy luận trùng biên trả `UNKNOWN`/xung đột chưa giải quyết.
- Luồng trả lời làm rõ và tiếp tục cùng run (`CLARIFY`/resume) thuộc Ticket 19; xác định đơn vị phụ trách và đầu mối liên hệ chi tiết có căn cứ thuộc Ticket 20 (Ticket 18 chỉ đưa hướng dẫn liên hệ thận trọng không suy đoán); kiểm chứng toàn bộ nhận định mở rộng thuộc Ticket 21.
