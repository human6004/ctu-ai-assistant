# 17: Tra đúng phiên bản khi quy định thay đổi hoặc có chuyển tiếp

Status: done

Blocked by: 08, 11

Giai đoạn: P3

User story: 5, 6, 7, 8, 38, 39, 45

**Mục tiêu.** Cán bộ hỏi về sự việc đã xảy ra hoặc dùng cụm từ cũ vẫn nhận đúng điều khoản theo thời điểm và biết lúc nào cần bổ sung mốc thời gian.

**Phạm vi.** FR-QA-05, E-01, E-02, E-04, E-07. Nhận diện và trích điều khoản chuyển tiếp ở mức tối thiểu. Không tự động mã hóa điều kiện tự do. Việc nêu ngày trong mọi câu trả lời pháp lý (story 6, FR-QA-17) vẫn PROPOSED.

**Chủ trì và giao diện.** `ai.rules` và `ai.retrieval` chọn `LegalUnitVersion` từ `LegalUnit`, `LegalEffect`, `TransitionRule` và ngày của lượt. Trả căn cứ, lý do hoặc dữ kiện thiếu cho `runtime` và thẻ trích dẫn. Dùng cùng quy tắc cho tra cứu độc lập.

**Seam kiểm thử.** Seam 3 kiểm bảng thời gian trên căn cứ cấu trúc. Seam 1 kiểm hỏi đáp với release fixture, adapter mô hình giả và ngày hỏi kiểm soát được. Đối chiếu nguyên văn và phiên bản đã lưu.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 52 ngày và căn cứ |
| Backend/Domain Owner | 17 hiệu lực, phiên bản và chuyển tiếp |
| Integration Owner | 17 nối ngày xét với Citation và cảnh báo |
| Acceptance Owner | 17 · S3+S1, hai mốc, biên chưa rõ, đọc lại |
| Dữ liệu và điều kiện kiểm | **Thử** · thời điểm có kiểm soát và release thử. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [08](08-doi-chieu-quan-he-phap-ly.md), [11](11-tra-truc-tiep-co-trich-dan.md).
- Ticket phụ thuộc trực tiếp gồm [18](18-doi-tuong-va-xung-dot.md), [32](32-tra-cuu-va-mo-nguon.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [52](52-ui-user.md).

## Tiêu chí nghiệm thu

- [x] Ưu tiên ngày áp dụng người dùng nêu, sau đó `event_date`, mặc định ngày hỏi. Đổi ngày ban hành, ngày ghi nhận hoặc ngày kích hoạt release không tự đổi mốc xét.
- [x] Với một khoản bị sửa, hai ngày trước và sau trả đúng hai phiên bản, khoản khác vẫn giữ nguyên. Kiểm thêm đánh số lại, thay thế hoặc bãi bỏ toàn văn, hết thời hạn, nhiều lần tạm ngưng rồi tiếp tục. Đính chính chưa xác minh không tự đổi hiệu lực.
- [x] Từ khóa chỉ khớp phiên bản cũ vẫn tìm ra đơn vị pháp luật, trả phiên bản áp dụng và ghi chú khác biệt. Nội dung ghép chưa xác minh phải trích cả khoản gốc và khoản sửa đổi, không lấy bản ghép làm căn cứ.
- [x] Quy chế kèm quyết định ưu tiên hiệu lực riêng, chỉ kế thừa khi có căn cứ rõ. Thiếu hoặc mâu thuẫn nguồn, phạm vi tác động chưa xác định hay trúng biên `effective_to` chưa chốt (TBD) trả `UNKNOWN` cho phần bị ảnh hưởng.
- [x] Trích đúng điều khoản chuyển tiếp và lý do nếu đủ căn cứ tiếp tục dùng phiên bản cũ. Thiếu ngày nộp hồ sơ có thể đổi kết luận thì nêu đúng dữ kiện cần làm rõ, không tự chọn bản mới. Luồng trả lời làm rõ thuộc 19.

## Comments

### 26/12/2026 · Triển khai và nghiệm thu Seam 3 + Seam 1 + Web UI trên Graph Release thử

Nhánh `feat/17-temporal-transition` trong worktree riêng từ `master` (`a9f1a12`). [Bằng chứng và ảnh nghiệm thu](../evidence/17/README.md) · [Kiểm thử Seam 3](../../../tests/rules/test_temporal_rules.py) · [Kiểm thử Seam 1](../../../tests/api/test_temporal_versioning.py) · [Temporal Legal Rules](../../../src/ctu_assistant/ai/rules.py).

- **AC1.** `ai.rules.resolve_as_of` và `ai.planning.resolve_dates` (gắn vào `backend/conversations.py` cùng `clock` kiểm soát ngày hỏi trên `create_app`) ưu tiên `explicit_as_of > event_date > question_date`. Bỏ qua ngày ban hành, ngày ký, ngày ghi nhận, ngày cập nhật, ngày kích hoạt release và ngày đi kèm số hiệu văn bản. Lưu `as_of_source` và `temporal_rules_version="1"` trong vết `RunTrace`.
- **AC2.** `ai.rules.resolve_unit_version` + `graph/queries.py` (`read_unit_temporal`, `exact_temporal_lookup`, `read_versions_temporal`) chọn đúng hai phiên bản trước/sau ngày sửa đổi (`d5-k1`: V1 `500.000` vs V2 `800.000`), giữ nguyên khoản không bị sửa (`d5-k2`). Kiểm đủ đánh số lại trên cùng `LegalUnit`, `REPLACE`/`REPEAL`/`EXPIRE` toàn văn, nhiều chu kỳ `SUSPEND`/`RESUME` và `CORRECT` chưa xác minh (`PENDING`) không đổi hiệu lực.
- **AC3.** Từ khóa chỉ có ở phiên bản cũ (`"hỗ trợ tập huấn"`) vẫn tìm ra `LegalUnit`, trả phiên bản hiệu lực kèm `Citation.note` và ghi chú khác biệt phiên bản. Với `AMEND`/`SUPPLEMENT`/`REPLACE` cấp `UNIT` chưa xác minh nội dung ghép (`UNVERIFIED_MERGE`), H1 (`ai/answer.py` `required_companions`) từ chối bản nháp thiếu khoản đi kèm và chỉ cho qua khi trích đủ cả khoản gốc lẫn khoản sửa đổi, không dùng bản ghép chưa xác minh làm căn cứ.
- **AC4.** Quy chế kèm quyết định (`PROMULGATES`) ưu tiên hiệu lực riêng (`OWN` + `EFFECTIVE_BY`), chỉ kế thừa (`INHERITED`) khi có căn cứ `inherit_clause`, thiếu căn cứ trả `UNKNOWN` (giữ E-02 không gán `doc_number` của quyết định ban hành lên quy chế kèm). Mở rộng tối thiểu `builder/intake.py` + `builder/relations.py` để ghi `LegalEffect` `scope="UNDETERMINED"` (`PENDING`, vẫn giữ `plan.pending`); thiếu/mâu thuẫn nguồn, phạm vi `UNDETERMINED` (cho phép `PARTIAL` với đơn vị khác `ACTIVE`) và trúng biên `effective_to` (TBD) đều trả `UNKNOWN` cho phần bị ảnh hưởng.
- **AC5.** Khi có `TransitionRule` đủ căn cứ (`event_date < before`), H1 bác bản nháp thiếu điều khoản chuyển tiếp (`missing_companion_citation`) và trả `ANSWERED` kèm cả hai thẻ Citation (`Citation.note` nêu rõ lý do chuyển tiếp). Khi thiếu `event_date` có thể đổi kết luận, trả `ABSTAINED` (`abstain_reason="missing_fact"`, `policy_action="CLARIFY"`), chỉ trích điều khoản chuyển tiếp đã kiểm H1 và không tự chọn bản mới (luồng trả lời làm rõ giữ thuộc 19). Tra cứu độc lập `Retriever.resolve_units(...)` dùng chung một bộ quy tắc `ai.rules.resolve_unit_version`.

### 26/12/2026 · Review độc lập và hồi quy

**Đạt 5/5 AC trên fixture.** Đối chiếu AC gốc ở `a9f1a12` và đặc tả. Review lại Standards và Spec sau sửa không còn lỗi chặn trong các ca đã báo.

- **Standards.** Bỏ kết luận hết hiệu lực khi không có căn cứ đã kiểm. H1 đọc lại điều khoản chuyển tiếp trước khi yêu cầu làm rõ. Tách quan hệ chờ xác minh khỏi quan hệ đã đối chiếu. Dùng màu cảnh báo chung, sửa bằng chứng đánh số lại và dùng chung logic đọc hồ sơ, hợp nhất căn cứ.
- **Spec.** Tái hiện rồi sửa lỗi ngày ghi nhận, ngày không hợp lệ, hết hạn từng khoản, biên trùng ngày, kế thừa thiếu căn cứ và vị trí không xác định. Ngăn ghi chú gọi bản tương lai là bản cũ. Bắt buộc trích đủ hai phía của bản ghép chưa xác minh, kể cả khi nháp chỉ trích khoản sửa đổi. Vượt giới hạn tám nhận định thì từ chối an toàn.
- **Chuyển tiếp.** Trong ca cấu trúc `before` của ticket, mốc so sánh là ngày nộp thực tế. Ngày phát sinh có thể quyết định `as_of`. Hạn nộp, ngày dự kiến, phủ định và ngày phát sinh không chứng minh đã nộp. Điều khoản nguồn tạm ngưng không được dùng để kết luận hoặc yêu cầu làm rõ. Không giải mã điều kiện tự do.
- **Kiểm thử.** Seam 3 **22/22**, Seam 1 **8/8** trong nhóm **91/91** gồm rules, kiểm ranh giới import và API Ticket 17. Hai ca Builder `test_rel_effects` và `test_rel_unresolved` đạt. Ruff, mypy strict, khóa dependency, OpenAPI, SDK, ESLint, TypeScript, Vite và Node **21/21** đạt. Chromium kiểm 4 thẻ, 4 ghi chú, chi tiết nguồn, F5 và 4 kích thước. [Bằng chứng](../evidence/17/README.md).

Giữ `effective_to` TBD và FR-QA-17 PROPOSED. Dùng release thử và adapter mô hình giả. Chưa kiểm dataset thật hoặc Local LLM. Không triển khai Ticket 18, 19 hoặc 32.
