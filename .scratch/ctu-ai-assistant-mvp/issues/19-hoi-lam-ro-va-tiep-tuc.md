# 19: Hỏi đúng dữ kiện thiếu và tiếp tục lượt đang chờ

Status: done

Blocked by: 04, 18

Giai đoạn: P3

User story: 3, 4, 8, 9, 10, 11, 32, 33, 50, 58, 91

**Mục tiêu.** Khi căn cứ cần thâm niên hoặc thời điểm mà người dùng chưa nêu, Trợ lý hỏi ngắn và tiếp tục cùng lượt sau khi nhận trả lời. Người dùng có thể dừng lượt chờ.

**Phạm vi.** FR-QA-09, J1. Hỏi đúng một hoặc vài dữ kiện có thể đổi kết quả, trong hạn mức. Cơ chế một yêu cầu chờ mỗi thread và giới hạn chờ theo CODEBASE_DESIGN §4 là PROPOSED, thời gian cụ thể TBD.

**Chủ trì và giao diện.** `conversations` kiểm chủ sở hữu và lệnh từ `chat`. `ai.runtime` dùng interrupt/resume của LangGraph, `AsyncPostgresSaver`, `resume_run` và `cancel_run`, phối hợp `registry` giữ và nhả đích. Thread ánh xạ một hội thoại, không chứa dữ liệu định danh cá nhân.

**Seam kiểm thử.** Seam 1, REST + SSE thật với hai tài khoản, hai đích Neo4j, PostgreSQL thật, thời hạn thử ngắn và `ChatModelPort` giả. Kiểm qua kết quả lưu, khả năng resume và việc cấp đích cho job kế tiếp.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 52 nhập bổ sung, 55 bàn phím |
| Backend/Domain Owner | 19 yêu cầu làm rõ và checkpoint, 04 hủy |
| Integration Owner | 19 nối ô chat với resume cùng run |
| Acceptance Owner | 19 · S1, đua resume, hủy và hết hạn nhả đích |
| Dữ liệu và điều kiện kiểm | **Thử** · hai tài khoản, PostgreSQL, hai Neo4j và SSE. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [04](04-noi-lai-va-huy.md), [18](18-doi-tuong-va-xung-dot.md).
- Ticket phụ thuộc trực tiếp gồm [23](23-hoi-noi-tiep-va-tom-tat.md), [24](24-ghi-nho-va-xoa-giua-hoi-thoai.md), [26](26-cau-hoi-nhieu-ve.md), [27](27-quy-trinh-ho-so-bieu-mau.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [52](52-ui-user.md), [55](55-ui-mobile.md).

Nối cùng ô chat với yêu cầu đang chờ. Kiểm tiếp tục đúng một lần, ID tăng, đổi đích, hết hạn và hủy. Ghép đúng tin của từng đợt làm rõ trong cùng run. Thiết kế lưu cụ thể còn TBD.

## Tiêu chí nghiệm thu

- [x] Đã có thâm niên thì không hỏi lại. Nếu thiếu thì phát `clarify` kèm dữ kiện cần và lựa chọn nếu có, lưu câu hỏi, kết thúc đợt SSE bằng `run.completed` với `CLARIFY`. Không phát kết luận tạm. Không hỏi người dùng để bù căn cứ thiếu từ nguồn.
- [x] Checkpoint được mã hóa. Khi chờ, nhả suất suy luận, không giữ giao dịch SQL mở. ADMIN đổi release thì lượt chờ vẫn giữ đích cũ, Builder chưa dùng lại được. Khởi động lại API khôi phục liên kết còn hạn trước khi cấp đích.
- [x] Trả lời đúng yêu cầu chỉ tiếp tục một lần trên cùng `run_id` và release. ID sự kiện tăng tiếp, không lặp tin nhắn. Cập nhật `user_facts`, hiểu và định tuyến lại, kiểm H1 trước khi trả kết quả. Hết lượt hỏi không tạo vòng chờ mới.
- [x] Từ chối tài khoản khác, state tự gửi, yêu cầu cũ và resume trùng. Lượt mới trên cùng thread khi đang chờ báo xung đột, cho phép trả lời hoặc dừng lượt cũ.
- [x] Khi resume, hủy hoặc hết hạn đồng thời chỉ một thao tác thắng. Hủy hoặc hết hạn thì nhả đích, giữ lịch sử, không nhận trả lời muộn. Lượt độc lập sau đó dùng release hiện hành.

## Comments

### 26/12/2026 · Nghiệm thu cuối sau review độc lập

Đạt 5/5 tiêu chí. [Bằng chứng cuối và đối chiếu từng tiêu chí](../evidence/19/README.md). Standards Review và Spec Compliance Review đã kiểm toàn bộ thay đổi so với `bc9d7d7`, kể cả tệp mới, sau đó kiểm lại phần sửa. Không còn phát hiện cần xử lý.

- Sửa cài lại migration, bảo vệ checkpoint khi có lượt xếp hàng, kiểm quyền và hạn sau khi lấy khóa, khôi phục timer, giữ ngân sách và kiểm H1 khi resume. Hủy, hết hạn và resume chỉ cho một thao tác thắng. Đích Graph Release được giữ đến khi trạng thái và tác vụ đọc cho phép nhả.
- Sửa nối SSE, xử lý tab cũ và ghép cặp phản hồi. Kiểm riêng lịch sử chồng thời gian và mất biên nhận 202.
- Toàn bộ Pytest **430/430**, Playwright **226/226**, Node **21/21**. Các bước kiểm mã, kiểu, hợp đồng API, build và audit đều đạt. Dùng hạ tầng thử độc lập và mô hình giả. Cấu hình thử vẫn giữ nhãn thiết kế hiện hành.

### 26/12/2026 · Triển khai và nghiệm thu Seam 1 (PostgreSQL + 2 Neo4j + 2 tài khoản) + Web UI Chromium

Nhánh `feat/19-clarification-and-resume` trong worktree riêng tách từ `master` (`bc9d7d7`). [Bằng chứng và ảnh nghiệm thu](../evidence/19/README.md) · [Kiểm thử Seam 1](../../../tests/api/test_clarification_resume.py) · [Kiểm thử trích dữ kiện](../../../tests/rules/test_clarification_facts.py) · [Checkpointer mã hóa](../../../src/ctu_assistant/ai/memory.py) · [Runtime](../../../src/ctu_assistant/ai/runtime.py).

- **DB, checkpoint mã hóa và khóa đích.** Thêm `migrations/011_clarification.sql` (schema `ai`, trạng thái `waiting_clarification`/`expired` và `CLARIFY`, chỉ mục duy nhất 1 lượt chờ mỗi thread, `turn_seq`/`message_kind`/`clarification_id` cho nhiều tin trong 1 run, cập nhật `protect_reader` và `app.writable_graphs` giữ đích đang pin bởi lượt chờ còn hạn). `bootstrap.py` dựng bảng `PostgresSaver` trong schema `ai` bằng owner và chỉ cấp quyền DML cho `ctu_api`. `ai/memory.py` dùng `EncryptedPostgresSaver` (HKDF-SHA256 từ `message_key` + AES-256-GCM) đưa toàn bộ giá trị kênh vào `ai.checkpoint_blobs` đã mã hóa (`channel_values` rỗng `{}`, 0 plaintext trong cả 3 bảng checkpoint).
- **AI runtime và trích dữ kiện.** Mở rộng `ai/rules.py` (`extract_clarification_facts`, `build_clarification_options` rút từ đồ thị đã xác minh), `ai/retrieval.py` (truyền `state_facts`/`excluded_state_facts`, chỉ seed graph traversal từ `strong_units` và tránh kéo topic đuôi vào câu hỏi chuyển tiếp), `ai/answer.py` (`user_facts`) và `ai/runtime.py` (`await_clarification` dùng LangGraph `interrupt`/`Command(resume=...)`, tách `Budget` khỏi state checkpoint, giữ `as_of` khi bổ sung `event_date` cho `TransitionRule`, quay lại `understand` và kiểm H1 trước khi trả lời, chặn vòng chờ mới khi hết `max_clarify_per_turn`, và trả `False` an toàn khi gặp `InvalidTag` lúc khởi động lại).
- **Backend REST/SSE và UI chat.** Mở rộng `backend/events.py` (`Clarify`, `base_id` nối ID SSE tăng tiếp), `backend/conversations.py` (`POST /runs/{run_id}/clarification`, từ chối `404`/`422`/`409`, `recover_waiting` trước `reconcile_graphs`, timer hết hạn + hủy lượt chờ nhả đích qua `stop_idle`), `registry.py` (`pinned_release`, `expire_clarifications`), `deploy/compose.yaml` (`CLARIFY_TIMEOUT_SECONDS`), cùng `client/src/transport/chat.ts` và `client/src/chat/Chat.tsx` nối trực tiếp ô chat với lượt đang chờ (banner trạng thái, chip gợi ý, `Dừng lượt chờ`, tải lại `F5`, xử lý hết hạn và xung đột `409`).
- **Kết quả kiểm thử và hồi quy.** `ruff format --check` (**56** tệp), `ruff check`, `mypy --strict` (**56** tệp), `uv lock --check --offline`, `export_openapi.py`, `openapi-ts`, ESLint `--max-warnings 0`, `tsc --noEmit`, `vite build`, Node unit tests (**21/21**) đều đạt. Seam 1 + rules + CI imports đạt **25/25** (`test_clarification_resume.py` **4/4**, `test_clarification_facts.py` **2/2**, `test_imports.py` **19/19**). Hồi quy toàn bộ Pytest: lần chạy full đạt **393/400**, sau khi sửa 2 nguyên nhân gốc (`InvalidTag` trong `has_pending_clarification` và cột mới migration 011 trong `test_identity.py`) cùng thêm ca hồi quy Phase F, chạy lại 3 file bị ảnh hưởng đạt **14/14** và chạy lại bộ Ticket 19 đạt **25/25**. Chromium live UI (`client/dist`, `VITE_UI_PREVIEW=0`, HTTPS tự ký, PostgreSQL 17.11 + Neo4j 5.26) đạt **`UI_CHECK_OK` (exit 0)**, 0 `pageerror`, 0 lỗi console, 0 tràn ngang trên `1440×900`, `820×1180`, `390×844`, `320×640`.
- **Giới hạn còn lại.** Chỉ dùng fixture và adapter giả cho `ChatModelPort`/`EmbeddingPort` (chưa chạm dataset thật hay Local LLM thật); cấu hình giới hạn chờ giữ `PROPOSED`/`TBD`; không làm trước các ticket khác (20, 23, 24, 26, 27).
