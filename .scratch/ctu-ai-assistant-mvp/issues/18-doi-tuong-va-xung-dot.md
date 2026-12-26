# 18: Đối chiếu đối tượng và phân biệt quy định chung, riêng, xung đột

Status: done

Blocked by: 15, 17

Giai đoạn: P3

User story: 9, 12, 13, 20, 21, 22, 23, 57, 62

**Mục tiêu.** Người hỏi thay đồng nghiệp thấy đúng nhóm đối tượng, biết quy định nào của CTU, quy định nào của đơn vị và vì sao có thể hoặc chưa thể chọn quy định áp dụng.

**Phạm vi.** FR-QA-06, FR-QA-16, FR-QA-18, E-03 và E-05. Dùng nhãn đã xác minh, điều kiện nguyên văn có nguồn gắn với phiên bản. Mã hóa điều kiện có cấu trúc và dùng LLM so điều kiện tự do vẫn EXPERIMENTAL.

**Chủ trì và giao diện.** `ai.rules` nhận dữ kiện có nguồn gốc và căn cứ do `ai.retrieval` đọc, chuyển kết quả kiểm cùng dữ kiện thiếu cho Decision Policy. `ai.answer` trình bày quy định, giả định và lý do đã kiểm trên chat.

**Seam kiểm thử.** Seam 3, bảng cùng một tình huống đổi đối tượng, mốc và thẩm quyền. Seam 1, hỏi qua hai tài khoản có hồ sơ khác nhau trên release fixture, dùng adapter giả gợi ý chọn sai quy định.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 52 giả định áp dụng |
| Backend/Domain Owner | 18 xét đối tượng và thẩm quyền, 29 cấp ngữ cảnh |
| Integration Owner | 18 nối ngữ cảnh phiên với quy tắc và giải thích |
| Acceptance Owner | 18 · S3, [S1 bắt buộc](../reviews/ticket-ownership-audit.md#nghiem-thu-18) hai tài khoản, có hỏi thay |
| Dữ liệu và điều kiện kiểm | **Thử** · S3 dùng hồ sơ có kiểu. S1 cần phiên thật từ 29. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [15](15-quyet-dinh-khi-thieu-can-cu.md), [17](17-hieu-luc-va-chuyen-tiep.md).
- Ticket phụ thuộc trực tiếp gồm [19](19-hoi-lam-ro-va-tiep-tuc.md), [20](20-don-vi-phu-trach-va-lien-he.md), [21](21-kiem-chung-toan-bo-cau-tra-loi.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [52](52-ui-user.md).
- Phối hợp ngoài DAG với [29](29-cap-va-quan-ly-tai-khoan.md).

### Acceptance Gate · Phương án B

- **S3** dùng fixture hồ sơ có kiểu, thay đổi đối tượng, đơn vị, chức danh, ngày và thẩm quyền. Có thể bắt đầu sau UI First và 15, 17.
- **S1 bắt buộc** qua REST/SSE. 29 cung cấp `user_context` thật do Backend tạo từ phiên, gồm định danh, đơn vị và chức danh. Dùng hai tài khoản đăng nhập có hồ sơ khác nhau, cùng tình huống và ca hỏi thay. Kiểm cách ly, giả định và ưu tiên đối tượng nêu rõ. Giữ release fixture và adapter gợi ý sai. Không tiêm hồ sơ từ client. Frontend không quyết quyền hay đối tượng áp dụng.
- Ghi bằng chứng riêng cho S3 và S1 trong Comments. Thiếu phiên thật thì ghi “S1 chưa kiểm”. **Chưa đạt S1 không được chuyển done**. Đây là điều kiện nghiệm thu, không thêm 29 vào phụ thuộc cứng. 19–21 vẫn chờ 18.

## Tiêu chí nghiệm thu

- [x] Đối tượng nêu rõ trong câu hỏi thắng gợi ý hồ sơ. Nếu dùng hồ sơ hoặc ngữ cảnh mặc định ảnh hưởng kết luận thì nêu giả định. Không đồng nhất `Subject` với vai trò phần mềm. Không dùng hồ sơ hay memory làm căn cứ.
- [x] Kiểm nhiều nhóm đối tượng, đơn vị và điều kiện tại phiên bản đang xét, trả `SATISFIED`, `NOT_SATISFIED` hoặc `UNKNOWN`. Chưa xác minh hoặc thiếu dữ kiện thì không suy đoán. Chỉ chuyển sang hỏi lại khi dữ kiện ấy có thể đổi kết luận.
- [x] Giữ quy định chung khi ưu tiên quy định riêng phù hợp. `audience` chỉ gợi ý. Mọi tài khoản đã đăng nhập vẫn tra được mọi văn bản đã phát hành theo ADR-0002.
- [x] Phân biệt hai quy định bổ sung nhau với hai quy định xung đột. Chỉ chọn khi đủ căn cứ về hiệu lực, chuyển tiếp, phạm vi, thẩm quyền và phân cấp. Quy tắc suy luận có nguồn, phiên bản và release, được trích dẫn cùng lý do.
- [x] Thiếu quy tắc đã xác minh thì không mặc định bản mới, bản riêng hay cấp tổ chức cao hơn thắng. Nêu các nguồn mâu thuẫn và cảnh báo. Sau khi hết khả năng tìm, chỉ giữ phần độc lập đã kiểm hoặc trả `ABSTAINED` với `conflict`. Hướng dẫn liên hệ theo 20.

## Comments

### 26/12/2026 · Triển khai và nghiệm thu S3 + S1 (phiên thật 29) + Web UI trên Graph Release thử

Nhánh `feat/18-subject-and-conflict` trong worktree riêng tách từ `master` (`50254f2`). [Bằng chứng và ảnh nghiệm thu](../evidence/18/README.md) · [Kiểm thử Seam 3](../../../tests/rules/test_applicability_and_conflict.py) · [Kiểm thử Seam 1](../../../tests/api/test_applicability_conflict.py) · [Rules](../../../src/ctu_assistant/ai/rules.py).

- **Bằng chứng Seam 3 (48/48 đạt).** [test_applicability_and_conflict.py](../../../tests/rules/test_applicability_and_conflict.py) (**29/29**) và [test_precedence_safety.py](../../../tests/rules/test_precedence_safety.py) (**19/19**). `ai.rules` bổ sung `APPLICABILITY_RULES_VERSION="1"`, `CONFLICT_RULES_VERSION="1"` cùng các hàm thuần định tính (`extract_question_applicability`, `resolve_effective_facts`, `evaluate_applicability`, `resolve_applicable_rules`). Kiểm đủ ưu tiên `question > state > short_term_memory > long_term_memory > profile`, loại bỏ phủ định đối tượng/đơn vị (gồm chức danh kép và phủ định không nêu thay thế xóa gợi ý hồ sơ cũ), giữ dữ kiện hỏi thay đặt cuối câu mà không rò rỉ thông tin người nói, chặn đồng nhất vai trò phần mềm (`USER`/`LEGAL_OFFICER`/`ADMIN`) với `Subject`, bỏ qua `account_only_unit` làm `org_id` pháp lý, giữ `used_assumptions` trên cả `UNKNOWN`/`NEEDS_CLARIFICATION`, bỏ qua điều khoản `INACTIVE` trong `unknown`, logic 3 giá trị (`SATISFIED`/`NOT_SATISFIED`/`UNKNOWN`) cho đa chiều đối tượng + cây `Organization` (`BELONGS_TO`, biên `effective_to` TBD) + `ConditionExpr`, materiality khi phát `FactRequirement`, ưu tiên quy định riêng trong khi giữ quy định chung CTU (`audience` chỉ là gợi ý), phân biệt bổ sung vs xung đột, chống thắng mặc định khi `legal_rank=0`/lệch bậc trên VBQPPL hoặc chu trình/xung đột quy tắc, và bảng 11 biến thể cùng tình huống.
- **Bằng chứng Seam 1 bắt buộc — Phương án B (15/15 đạt, PostgreSQL 17.11 + Neo4j 5.26 + phiên thật 29).** [test_applicability_conflict.py](../../../tests/api/test_applicability_conflict.py) (**5/5**), [test_applicability_metadata.py](../../../tests/api/test_applicability_metadata.py) (**4/4**) và [test_conflict_h1.py](../../../tests/api/test_conflict_h1.py) (**6/6**). Snapshot fixture chạy đầy đủ quy trình Builder `run_once` / `stage` / `verify_release` → `LEGAL_OFFICER` duyệt → `ADMIN` kích hoạt (cùng kiểm thử staging `test_rel_precedence_delegation_and_org_hierarchy` **1/1** đạt cho `BELONGS_TO`, `DELEGATED_BY`, `COMPLEMENTS`, `PrecedenceRule`, chặn quy tắc chưa xác minh, phân cấp thiếu vế và `condition_expr` thiếu nguyên văn vào `plan.pending` + `application_pending=True`). Tạo 3 tài khoản thật qua `POST /api/v1/admin/users` (Account A `USER` Khoa CNTT/Viên chức giảng dạy, Account B `LEGAL_OFFICER` Khoa Kinh tế/Chuyên viên, Account C `USER` đơn vị tự nhập `account_only=True`). Kiểm REST/SSE cho: cách ly hai tài khoản (`404`), từ chối client tiêm `user_context` (`422`), `Giả định áp dụng` khi dùng hồ sơ và ẩn giả định khi hỏi thay đồng nghiệp, cập nhật hồ sơ `PATCH /me/preferences`, tra cứu chéo đơn vị theo ADR-0002, làm rõ có chọn lọc (`missing_fact` + `CLARIFY`) vs điều kiện tự do chưa mã hóa (`UNKNOWN`, cờ `structured_conditions_enabled=False` mặc định), fail-closed khi `targeted_retrieve` chạm `application_pending`/`UNKNOWN` hoặc thiếu kiểm chứng thẩm quyền/verifier, chặn adapter giả gợi ý sai (`superseded_regulation`, `missing_companion_citation`, `conflicted_regulation`, ẩn trích dẫn chưa kiểm khi hết budget) để trả `ANSWERED` (kèm `rule_id`/`rule_version`/`release_id` và `reasoning_rule_ids` trong `RunTrace`), `PARTIAL/conflict` hoặc `ABSTAINED/conflict` kèm cảnh báo và hướng dẫn liên hệ thận trọng theo 20.
- **Kiểm tra Web UI trên Chromium (UI_CHECK_OK, exit 0).** Kiểm bản build mặc định (`client/dist`, `VITE_UI_PREVIEW=0`) qua HTTPS tự ký (`https://localhost:18443`, cookie `__Host-ctu` thật) trên 5 lượt hỏi (`Giả định áp dụng`, hỏi thay đồng nghiệp, xung đột đã giải quyết theo `pr-deleg-ctu`, `PARTIAL/conflict`, `ABSTAINED/conflict`), tải lại `F5`, mở `Đối chiếu nguồn và phiên bản` và kiểm 4 kích thước (`1440×900`, `820×1180`, `390×844`, `320×640`): 0 `pageerror`, 0 lỗi console sau đăng nhập, 0 tràn ngang.
- **Kiểm tra chất lượng, review độc lập hai hướng và hồi quy.** Đã rà soát lại theo Standards và Spec Compliance, sửa qua TDD các lỗi phát hiện (phủ định đối tượng/đơn vị, giữ `used_assumptions` trên `UNKNOWN`/`CLARIFY`, loại `INACTIVE` khỏi `unknown`, chặn `legal_rank=0`/lệch bậc trên `NORMATIVE`, chặn `condition_expr` thiếu nguyên văn và phân cấp thiếu vế ở Builder, khóa fail-closed `targeted_retrieve` khi gặp `application_pending`, bảo vệ `format_scope_and_precedence_notes`, bỏ cờ thừa `prose_only_restatement`/`condition_fact_key`/`matched_scope`, gộp helper kiểm chứng companion). `ruff format --check` (**52** tệp), `ruff check`, `mypy --strict` (**52** tệp), `uv lock --check --offline`, `export_openapi.py`, `openapi-ts`, ESLint `--max-warnings 0`, `tsc --noEmit`, `vite build`, Node tests **21/21** và toàn bộ Pytest **394/394** đều đạt.
- **Giới hạn còn lại.** Dùng fixture và adapter giả (chưa dùng dataset thật hoặc Local LLM thật); mã hóa điều kiện tự do giữ `EXPERIMENTAL`, biên `effective_to` giữ `TBD`; luồng tiếp tục làm rõ thuộc 19, xác định đầu mối liên hệ chi tiết thuộc 20, kiểm chứng mở rộng thuộc 21.
