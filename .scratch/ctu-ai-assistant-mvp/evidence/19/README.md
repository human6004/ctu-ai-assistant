# Ticket 19 · Hỏi đúng dữ kiện thiếu và tiếp tục lượt đang chờ

26/12/2026 · [Ticket 19](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/19-hoi-lam-ro-va-tiep-tuc.md) · [Kiểm thử Seam 1](../../../../tests/api/test_clarification_resume.py) · [Kiểm thử trích dữ kiện](../../../../tests/rules/test_clarification_facts.py) · [Checkpointer mã hóa](../../../../src/ctu_assistant/ai/memory.py) · [Runtime](../../../../src/ctu_assistant/ai/runtime.py)

Nhánh `feat/19-clarification-and-resume` trong worktree riêng tách từ `master` (`bc9d7d7`). Kiểm thử tích hợp Seam 1 chạy trên PostgreSQL 17.11 và hai đích Neo4j 5.26 Community thật (`neo4j-blue`, `neo4j-green`) qua Testcontainers với hai tài khoản thật tạo qua Ticket 29 (`POST /api/v1/admin/users`), chỉ giả lập `ChatModelPort` và `EmbeddingPort`; không chạm dataset thật hay Local LLM thật.

## Kết quả cuối sau review · 26/12/2026

Đạt cả 5 tiêu chí. Hai lượt kiểm thử toàn phần dưới đây đều kết thúc với mã thoát 0. Các lượt bị ngắt và kết quả 393/400 trước review không tính vào kết quả cuối.

- `uv run --locked pytest -v` đạt **430/430** trong 20 phút 26 giây, gồm 12 ca tích hợp làm rõ và 23 ca trích dữ kiện. Testcontainers cấp cơ sở dữ liệu riêng.
- `pwsh -NoProfile -File deploy/test-web.ps1` đạt **226/226** trong 10,1 phút, gồm 5 ca Ticket 19. Compose dùng cổng 9443, cơ sở dữ liệu và tài khoản riêng. Stack thử đã được gỡ.
- `uv lock --check --offline`, Ruff format và lint, mypy strict trên 56 tệp, xuất OpenAPI, sinh SDK, ESLint, TypeScript, Vite và `git diff --check` đều đạt. Node đạt **21/21**. `npm audit` và `pip-audit` trên dependency đã khóa không phát hiện lỗ hổng đã biết. Vite còn hai cảnh báo `MODULE_LEVEL_DIRECTIVE` từ `lucide-react`.

### Hồi quy phát hiện khi chạy toàn bộ

- [Lịch sử dài](../../../../tests/api/test_conversations.py) từng so thời điểm tạo tin theo từng cặp dù hai lượt có thể chồng thời gian. Ca 101 lượt nay đợi từng `run.completed` và vẫn kiểm đủ 200 tin mới nhất theo thời gian. Ca gửi đồng thời kiểm câu sau đến trước đáp án trước, lịch sử vẫn ghép đúng từng lượt.
- [Báo sai](../../../../client/src/chat/Chat.tsx) từng lấy câu hỏi đầu tiên khi có hai câu hỏi gốc cùng run. Bản sửa bỏ qua tin làm rõ và tin bổ sung, chỉ cho phản hồi khi còn đúng một cặp theo thứ tự. [Playwright](../../../../client/tests/chat.spec.ts) mở hộp phản hồi của đúng đáp án sau SSE 410 và kiểm cả câu hỏi gốc.
- [Forward sau mất 202](../../../../client/tests/user.spec.ts) tái hiện lỗi 3/8 lần khi GET chỉ trả một tin `running`. Bài kiểm đối chiếu bản lưu tại thời điểm Forward, vẫn đòi đủ cặp sau tải lại, đúng hội thoại và không POST trùng. Chạy riêng đạt **8/8** rồi đạt trong lượt toàn bộ.

## Review độc lập sau triển khai

Mốc so sánh `bc9d7d7` trên `master`. Review gồm cả tệp mới chưa được Git theo dõi. Các ca dưới đây bổ sung cho vòng kiểm thử đầu.

### Standards

- [Cài lại trên volume cũ](../../../../tests/api/test_identity.py) từng lỗi `runs_execution_check`. Các ràng buộc tạm ở 003 và 010 không quét lại dữ liệu trước khi 011 kiểm tra ràng buộc cuối trong cùng giao dịch.
- [Quyền sở hữu và khóa](../../../../src/ctu_assistant/backend/conversations.py) được kiểm trước khi chuyển trạng thái. Ca tài khoản B đọc hoặc hủy lượt quá hạn đang bị khóa của A phải trả 404 ngay. Ca gửi trước hạn nhưng phải chờ khóa đến sau hạn phải kết thúc `expired`.
- [Registry](../../../../migrations/011_clarification.sql) chỉ nhả đích sau khi chuyển trạng thái được ghi nhận. Ca kiểm giữ khóa ghi tin trả lời qua hạn, dùng quyền Builder kiểm tra đích vẫn chưa ghi được, rồi tiếp tục đúng release cũ.
- Hủy khi kiểm tra hàng đợi không được khởi chạy mô hình. Ca kiểm trì hoãn truy vấn PostgreSQL và hủy sau khi có biên nhận. Chỉ đợt nhận hủy được xóa `draining` sau khi tác vụ đã thoát. Mốc đo thời gian của lượt giữ từ câu gốc qua các lần resume, kể cả sau khởi động lại.
- [Luồng SSE](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/docs/API_DESIGN.md) trả 410 cho con trỏ cũ bị hụt sự kiện. Vết truy xuất của câu trước được xóa khi mở run độc lập.

### Spec

- [Seam 1](../../../../tests/api/test_clarification_resume.py) kiểm câu đã vào hàng trước khi lượt trước hỏi làm rõ. Câu xếp hàng kết thúc `UNAVAILABLE/clarification_pending`, giữ nguyên checkpoint. Gửi câu mới sau khi đã chờ vẫn nhận 409.
- Sau restart, timer dùng khoảng thời gian còn lại từ PostgreSQL. Ca kiểm khóa dòng sau hạn trước khi GET, phát hiện nếu chỉ GET mới làm hết hạn. Lệnh dừng từ tab cũ phải mang đúng ID đang chờ.
- Resume giữ số lần gọi công cụ và mô hình, số lần hỏi, số lần sinh lại và thời gian xử lý đã dùng. Thời gian chờ người dùng tính riêng. Ca hai vòng đặt `max_tool_calls=32` cho cả run. Router nhận cả câu bổ sung. Ca H1 cố tình sinh sai số tiền ở đợt resume, kiểm một lần sinh lại và kết quả đúng.
- [Quy tắc](../../../../tests/rules/test_clarification_facts.py) phân biệt “chưa hết tập sự” với “đã hết tập sự”, giữ cận thâm niên và chỉ đưa gợi ý khi một ngưỡng đủ phân biệt. Thử thâm niên trên đồ thị fixture bật `structured_conditions_enabled=True` (EXPERIMENTAL). Cấu hình mặc định vẫn tắt.
- Câu “đã công tác tại trường 6 năm” cung cấp đủ thâm niên. “Chưa làm việc đủ 5 năm” giữ cận dưới 5 năm. Khi còn điều kiện nguồn chưa kiểm chứng hoặc chưa mã hóa thành quy tắc, hệ thống không hỏi dữ kiện người dùng để bù. `max_clarify_per_turn` đếm số lần hỏi trên một run theo Ticket 19, mỗi lần có thể hỏi nhiều dữ kiện.
- [Playwright](../../../../client/tests/chat.spec.ts) kiểm tab khác gặp 409, nháp riêng từng vòng, dừng đúng yêu cầu và nối SSE sau resume. Các ca này dùng phiên và hội thoại thật trên Compose thử riêng, giả lập phản hồi làm rõ ở biên HTTP. Seam 1 kiểm độc lập API với PostgreSQL và hai Neo4j thật.

## Đối chiếu nghiệm thu

1. **AC1 — Đã có dữ kiện thì không hỏi lại; thiếu thì phát `clarify` kèm dữ kiện thiếu và lựa chọn nếu có, lưu câu hỏi, kết thúc SSE bằng `run.completed` với `CLARIFY`; không phát kết luận tạm; không hỏi để bù căn cứ thiếu từ nguồn.**
   - Seam 1 (`test_ac1_ac3_clarify_resume_h1_event_ids_transition_and_limit`) và quy tắc trong `tests/rules/test_clarification_facts.py`.
   - Khi người dùng đã nêu đủ thâm niên và tình trạng tập sự (`6 năm`, `đã hết tập sự`), hệ thống trả `ANSWERED` trực tiếp, không phát sự kiện `clarify`.
   - Khi nguồn thiếu văn bản được dẫn chiếu (`99/2026/TT-BTC`, `MISSING_DOCUMENT`), hệ thống trả `ABSTAINED/missing_data` mà không hỏi người dùng.
   - Khi thiếu dữ kiện trọng yếu (`years_of_service`, `on_probation`, hoặc `event_date` cho `TransitionRule`), hệ thống lưu tin `assistant` với `message_kind='clarify'`, phát sự kiện `clarify` (kèm `clarification_id`, `missing_facts`, `options` rút từ đồ thị đã xác minh, `expires_at`), không phát `answer.delta` hay kết luận tạm, rồi kết thúc đợt SSE bằng `run.completed` với `status='CLARIFY'` và `abstain_reason='missing_fact'`.
2. **AC2 — Checkpoint được mã hóa; khi chờ nhả suất suy luận và không giữ giao dịch SQL mở; ADMIN đổi release vẫn giữ đích cũ, Builder chưa dùng lại được; khởi động lại API khôi phục liên kết còn hạn trước khi cấp đích.**
   - Seam 1 (`test_encrypted_postgres_checkpointer_roundtrip_and_zero_plaintext`, `test_ac2_ac5_slot_release_target_pin_restart_recovery_cancel_expire_and_races`).
   - `EncryptedPostgresSaver` (`src/ctu_assistant/ai/memory.py`) dùng khóa dẫn xuất HKDF-SHA256 từ `message_key` + AES-256-GCM (`EncryptedSerializer` + `JsonPlusSerializer` allowlist), ghi toàn bộ giá trị kênh (gồm cả kiểu nguyên thủy) vào `ai.checkpoint_blobs` đã mã hóa (`+aesgcm`) để `ai.checkpoints.checkpoint -> 'channel_values'` rỗng `{}` và 0 plaintext trong cả 3 bảng `ai.checkpoints`, `ai.checkpoint_blobs`, `ai.checkpoint_writes` (`thread_id == conversation_id`, không PII). `ctu_api` chỉ có quyền DML trên schema `ai`.
   - Với `concurrency=1`, khi Run A đang `waiting_clarification`, tài khoản thứ hai vẫn gửi và hoàn tất ngay (suất suy luận đã nhả), `pg_stat_activity` có `0` kết nối `idle in transaction%`.
   - Khi ADMIN kích hoạt Release 2 trên `neo4j-green`, lượt chờ Run A vẫn giữ `neo4j-blue` (`app.writable_graphs` và trigger `protect_reader` trong `migrations/011_clarification.sql`): `neo4j-blue` tiếp tục chạy, `POST /releases/jobs` trả `409`.
   - Sau khi khởi động lại API, `Runs.recover_waiting()` chạy trước `reconcile_graphs` và trước khi nhận request: khôi phục timer hạn chờ cho lượt còn hạn (Builder vẫn nhận `409`), tự chuyển `expired` các lượt đã quá hạn khi API tắt (Phase E), và tự chuyển `interrupted` + nhả đích nếu checkpoint không giải mã được do đổi `message_key` (`InvalidTag`, Phase F) mà không làm gãy startup.
3. **AC3 — Trả lời đúng yêu cầu chỉ tiếp tục một lần trên cùng `run_id` và release; ID sự kiện tăng tiếp, không lặp tin nhắn; cập nhật `user_facts`, hiểu và định tuyến lại, kiểm H1 trước khi trả kết quả; hết lượt hỏi không tạo vòng chờ mới.**
   - Seam 1 (`test_ac1_ac3_clarify_resume_h1_event_ids_transition_and_limit`, `test_ac2_ac5_...` Phase B).
   - `POST /runs/{run_id}/clarification` trả `202` (`Resumed(run_id, last_event_id)`), tiếp tục cùng `run_id` và đúng release cũ (`1.000.000` của Release 1 dù Release 2 `1.500.000` đã Active). ID SSE đợt 2 bắt đầu đúng `last_event_id + 1` và tăng liên tiếp.
   - Tin nhắn lưu đúng 4 bản ghi trên cùng `run_id`: `question` → `clarify` → `clarification_reply` → `answer`, không trùng lặp.
   - Node `await_clarification` hợp nhất `user_facts` / `clarify_event_date` (giữ nguyên `as_of` hiện hành cho `TransitionRule` khi bổ sung ngày nộp hồ sơ → `TRANSITION_APPLIED` `2.000.000`) rồi quay về `understand` → định tuyến → truy xuất → kiểm H1 (bác bản nháp sai `9.999.999` trước khi phát `answer.delta`).
   - Khi đã hết `max_clarify_per_turn=1` và người dùng trả lời mơ hồ (`"Tôi không nhớ rõ"`), hệ thống kết thúc `ABSTAINED`, không tạo vòng chờ mới.
4. **AC4 — Từ chối tài khoản khác, state tự gửi, yêu cầu cũ và resume trùng; lượt mới trên cùng thread khi đang chờ báo xung đột, cho phép trả lời hoặc dừng lượt cũ.**
   - Seam 1 (`test_ac4_rejects_other_account_forged_state_stale_duplicate_and_thread_conflict`).
   - Tài khoản khác trả `404`; payload chứa trường thừa (`state`, `user_facts`, `user_context`, `release_id`, `thread_id`) bị Pydantic `extra="forbid"` từ chối `422`; `clarification_id` sai hoặc của vòng cũ trả `409`; hai request resume đồng thời cho cùng `clarification_id` chỉ đúng 1 nhận `202`, request còn lại `409`; lượt bổ sung thiếu 1 phần với `max_clarify_per_turn=2` chỉ hỏi lại đúng dữ kiện còn thiếu (`on_probation`), không hỏi lại `years_of_service`; gửi câu hỏi mới trên cùng hội thoại đang chờ trả `409`.
5. **AC5 — Khi resume, hủy hoặc hết hạn đồng thời chỉ một thao tác thắng; hủy hoặc hết hạn thì nhả đích, giữ lịch sử, không nhận trả lời muộn; lượt độc lập sau đó dùng release hiện hành.**
   - Seam 1 (`test_ac2_ac5_slot_release_target_pin_restart_recovery_cancel_expire_and_races` Phases C, D, E).
   - Đua đồng thời `cancel` vs `resume` và `resume` vs `expire` dưới row lock `FOR UPDATE` trên `app.runs`: chỉ đúng một thao tác thắng.
   - Sau khi hủy (`POST /runs/{run_id}/cancel`) hoặc hết hạn (`CLARIFY_TIMEOUT_SECONDS`): `stop_idle` dừng đích cũ (`neo4j-blue` sau Phase B, `neo4j-green` sau Phase D), Builder tạo job mới nhận `202`, lịch sử 2 tin (`question` + `clarify`) được giữ nguyên, trả lời muộn bị từ chối `409`, và câu hỏi độc lập tiếp theo trên cùng hội thoại dùng release hiện hành (`350.000` ở Release 2, `200.000` sau rollback về Release 1).

## Ảnh và kiểm tra Chromium ở vòng triển khai ban đầu

Chạy bản build mặc định (`client/dist`, `VITE_UI_PREVIEW=0`) qua HTTPS tự ký (`https://localhost:19443`, cookie `__Host-ctu` thật) cùng FastAPI, PostgreSQL 17.11 và Neo4j 5.26 thật. Kiểm đủ: (1) hỏi thiếu thâm niên → hiển thị câu hỏi làm rõ không có kết luận tạm, chip gợi ý bấm điền ô chat, banner `Đang bổ sung dữ kiện cho lượt chờ` + nút `Dừng lượt chờ` → tải lại `F5` giữ nguyên trạng thái chờ → chọn gợi ý và gửi dữ kiện bổ sung tiếp tục cùng run → `ANSWERED` (`1.000.000`, bác bản nháp `9.999.999`) kèm thẻ trích dẫn → tải lại `F5` giữ đủ 4 tin nhắn; (2) bấm `Dừng lượt chờ` → hiển thị `Đã dừng lượt hỏi.`, giữ lịch sử và hỏi câu mới thành công; (3) lượt chờ quá hạn → tải lại `F5` và cả gửi muộn nhận `409` đều cập nhật `Hết hạn bổ sung dữ kiện. Hãy đặt câu hỏi mới.`, giữ lịch sử và hỏi câu mới thành công; kiểm responsive ở 4 kích thước (`1440×900`, `820×1180`, `390×844`, `320×640`).

- [Đang chờ bổ sung dữ kiện kèm gợi ý và banner composer (Desktop)](clarify-waiting-desktop.png) (1440×900)
- [Đang chờ bổ sung dữ kiện trên Mobile](clarify-waiting-mobile.png) (390×844)
- [Sau khi bổ sung dữ kiện, tiếp tục cùng lượt và tải lại F5 (Desktop)](clarify-resumed-desktop.png) (1440×900)
- [Sau khi bổ sung dữ kiện và tải lại F5 trên Mobile](clarify-resumed-mobile.png) (390×844)
- [Dừng lượt chờ, giữ lịch sử và mở lại ô hỏi mới (Desktop)](clarify-cancelled-desktop.png) (1440×900)
- [Hết hạn bổ sung dữ kiện, giữ lịch sử và mở lại ô hỏi mới (Desktop)](clarify-expired-desktop.png) (1440×900)

Kết quả Chromium: **`UI_CHECK_OK` (exit 0)**, 0 `pageerror`, 0 lỗi console, 0 tràn ngang trên cả 4 kích thước (`1440`, `820`, `390`, `320` px).

## Lệnh và kết quả kiểm thử trước review

```powershell
uv run --locked ruff format --check src tests
uv run --locked ruff check src tests
uv run --locked mypy src tests
uv lock --check --offline
uv run --locked python src/export_openapi.py
npm --prefix client run generate
npm --prefix client run lint
npm --prefix client run build
node --test client/tests/android.unit.ts client/tests/mobile.unit.ts client/tests/navigation.unit.ts client/tests/sessionViews.test.ts
uv run --locked pytest -q
uv run --locked pytest -q tests/api/test_identity.py::test_upgrade_preserves_003_and_rolls_back_failed_ddl tests/api/test_applicability_conflict.py tests/api/test_temporal_versioning.py
uv run --locked pytest -q tests/rules/test_clarification_facts.py tests/ci/test_imports.py tests/api/test_clarification_resume.py
```

- `ruff format --check` (**56** tệp), `ruff check`, `mypy --strict` (**56** tệp), `uv lock --check --offline`: **đạt**.
- `export_openapi.py`, `openapi-ts`, ESLint `--max-warnings 0`, `tsc --noEmit`, `vite build`, Node unit tests (**21/21**): **đạt** (chỉ còn 2 cảnh báo `MODULE_LEVEL_DIRECTIVE` sẵn có của `lucide-react`).
- Pytest toàn bộ **400** bài: lần chạy full đạt **393/400** (phát hiện 2 nguyên nhân gốc ở 7 bài lỗi: `has_pending_clarification` chưa bắt `InvalidTag` khi đổi `message_key`, và `test_identity` chưa cộng cột mới của migration `011` vào `snapshot`); sau khi sửa cả hai và thêm ca hồi quy Phase F, chạy lại 3 file bị ảnh hưởng đạt **14/14** và chạy lại bộ Ticket 19 + CI imports đạt **25/25** (`test_clarification_facts.py` **2/2**, `test_imports.py` **19/19**, `test_clarification_resume.py` **4/4**).
- Chromium UI verification trên `client/dist` + PostgreSQL 17.11 + Neo4j 5.26 thật: **đạt (`UI_CHECK_OK`, exit 0)**.

## Giới hạn còn lại ngoài phạm vi Ticket 19

- Chỉ dùng snapshot fixture và adapter giả cho `ChatModelPort`/`EmbeddingPort`; chưa chạm dataset thật hay Local LLM thật.
- Cơ chế 1 yêu cầu chờ mỗi thread và giới hạn chờ (`CLARIFY_TIMEOUT_SECONDS`, mặc định 300s trong cấu hình thử) vẫn giữ nhãn `PROPOSED`/`TBD` theo CODEBASE_DESIGN §4 và OPEN_QUESTIONS.
- Không triển khai trước nội dung của các ticket phụ thuộc sau (20 đầu mối liên hệ, 23 hỏi nối tiếp và tóm tắt, 24 ghi nhớ giữa hội thoại, 26 câu hỏi nhiều vế, 27 quy trình/hồ sơ).
