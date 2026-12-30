# Ticket 10 · Đổi Graph Release và rollback khi vẫn có lượt đang chạy

25/12/2026 · [Ticket 10](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/10-kich-hoat-va-rollback-release.md) · [Hợp đồng REST](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/docs/API_DESIGN.md#chuyển-graph-release-ở-ticket-10) · [Kiểm thử S1 và S2](../../../../tests/builder/test_release.py)

Nhánh `codex/10-release` từ `c0e923d66f5c9381dc8a750f748792a133645963` trên master sau PR #31. Phụ thuộc 02 và 09 đã hoàn tất. Dùng TestClient của FastAPI, PostgreSQL 17.11 và hai Neo4j 5.26 Community trong Testcontainers. API và worker dùng role riêng. Fixture gồm văn bản tổng hợp, thư mục tạm và embedding giả. Test ghim lượt dùng Runtime thật, ChatModelPort giả giữ chậm câu chào, ghi nhận tham chiếu tại đầu vào `start_run`. Bộ hồi quy Ticket 04 kiểm thêm HTTPS và SSE qua Caddy.

## Đối chiếu nghiệm thu

1. **Quyền, trạng thái, đối chiếu đích.** `test_switch_requires_admin`, `test_activate`, `test_reject_mismatched_target`, `test_approved_target_reassigned`. USER và LEGAL_OFFICER nhận 403 ở cả hai lệnh. ADMIN dùng ID lạ nhận 404. Sai trạng thái, GraphLock bận, sửa nguyên văn mà giữ số node và cạnh, hoặc staging đã giao job khác đều bị chặn. Thiếu script trả 503. Cùng ADMIN duyệt và kích hoạt, giữ hai dấu cùng hai sự kiện audit. Ca bàn giao từ [09](../09/README.md) cấp lại đích **trước khi ghi Neo4j**. Hash vẫn đúng nhưng `graph_targets.job_id` đã khác. Backend đọc lại sau khi có GraphLock, hàm SQL kiểm lại trước khi đổi con trỏ. Release thử của 09 chưa có `graph_hash` nhận 409 trước khi gọi script, con trỏ giữ nguyên (`test_reject_mismatched_target`).
2. **Tính nguyên tử.** `test_activate`, `test_rollback`. Thay active, thêm lịch sử `activate → retire → rollback` và audit trong một giao dịch. View `app.active_organizations` lấy đúng bản chiếu từ descriptor theo con trỏ. Kiểm tên và `org_id` ở cả hai bản. Ép audit thành công bị từ chối, kiểm 500, audit thất bại, descriptor và bản chiếu cũ nguyên vẹn. Cài lại bootstrap trên DB thử có Active và Retired. Cuối `test_rollback`, role Builder bị từ chối sửa bản Active, bản Retired và gọi hàm chuyển.
3. **Ghim lượt.** `test_pin` dùng hai yêu cầu đồng thời của cùng ADMIN. Giữ hàng con trỏ để cả lệnh gửi và lệnh đổi cùng chờ trong PostgreSQL rồi nhả. Lượt đầu ghim blue, lượt kế tiếp xếp hàng ghim green. Hai profile embedding có model ID khác nhau. Kiểm tham chiếu bất biến lúc chạy AI, SSE, GET run, lịch sử và gửi lại cùng khóa. Chưa có bản phục vụ vẫn giữ hành vi của 02. Không phát địa chỉ kết nối hay tên instance qua SSE.
4. **Giữ và nhả đích.** `test_pin`, `test_cancelling_reader`, `test_idle_after_failed_build`. Kiểm 409 khi còn người đọc. Cờ `draining` giữ đích trong lúc producer đang xử lý hủy. Khi hoàn tất, kiểm container dừng và có thể khởi động lại để dựng. Dùng lại `app.writable_graphs` dưới GraphLock. Backend kiểm lại lúc khởi động và mỗi 30 giây khi có cấu hình điều khiển, kể cả job Failed. Kiểm thêm thứ tự SSE khi hủy ngay sau khi giao dịch nhận câu hỏi commit trong [hồi quy hội thoại](../../../../tests/api/test_conversations.py).
5. **Rollback.** `test_rollback`, `test_pin`, `test_misconfigured_idle_container`. Bật lại blue đã dừng, so định danh DB, nội dung, vector và index, giữ đúng hai job. Đánh dấu bản bị rút để lịch sử trả `needs_review` cho tin nhắn trợ lý, kể cả câu trả lời lưu muộn. Cấu hình tắt nhầm đích bị chặn. Nếu rollback không khớp hash, giữ active và dọn đích vừa bật. Nếu đích đã cấp lại, rollback cũ trả 409. Dựng và xác minh lại snapshot với ID mới, vẫn không thể dùng ID cũ.

## Thời gian rollback

Trong lượt hồi quy, đo trên cùng đồng hồ PostgreSQL của Testcontainers. Khi giữ GraphLock độc quyền để bật blue, `pg_stat_activity.xact_start` của giao dịch kiểm đích là `06:55:55.748639 UTC` ngày 25/12/2026. Dấu `history[-1].at` của lần rollback là `06:56:09.948859 UTC`. Chênh **14,200 giây** đến dấu chuyển, chưa tính commit và dọn green. Script khởi động lại đúng container, đợi Bolt, kiểm ID, index và hash. Không chạy Builder. Đây là một lần khởi động lạnh trên máy thử, chậm hơn kỳ vọng vài giây của story 92. Ticket yêu cầu ghi số đo thực tế, chưa đặt ngưỡng giây để chặn nghiệm thu.

Ở lượt chạy cuối, `test_rollback` đo bằng `perf_counter` từ trước POST đến khi FastAPI TestClient trả về, gồm cả tác vụ dọn green. JUnit ghi `rollback elapsed 17.400s`. Hai phép đo khác lượt, khác điểm kết thúc, không lấy hiệu để ước tính thời gian dọn đích. Sau review, lượt chạy lại `test_rollback` ghi `19.060s` cùng cách đo. Số đo dao động theo lần khởi động lạnh của container.

Khoảng cách với kỳ vọng "vài giây" của story 92 và ADR-0005 được ghi ở [K-21](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/docs/OPEN_QUESTIONS.md#k1-mâu-thuẫn-giữa-các-yêu-cầu), trạng thái TBD chờ tác giả. Ticket này không đổi R1' và không đặt ngưỡng thời gian.

## Cách vận hành thử

Cách bật tắt vẫn **PROPOSED** theo [ADR-0005](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/docs/adr/0005-release-hai-instance-neo4j.md). Trong test, `CTU_GRAPH_CONTROL` trỏ tới đường dẫn tuyệt đối của [script Python](../../../../src/ctu_assistant/graph/control.py). Biến máy chủ `CTU_BLUE_CONTAINER`, `CTU_GREEN_CONTAINER` chọn container, `CTU_BLUE_PASSWORD`, `CTU_GREEN_PASSWORD` là bí mật tạm. Script chạy trên máy có Docker CLI và Bolt qua cổng loopback, đọc ID container, dùng lệnh start/stop, không xóa volume. Backend không nhập Neo4j driver và không nhận lệnh Docker hay đích từ client. Không gắn Docker socket vào Compose. Cấu hình mặc định chưa bật điều khiển release.

Kiểm lại graph bằng SHA-256 trên dữ liệu đọc cùng định dạng với bước xác minh. Chi phí tăng theo kích thước graph. Bản thử cũ từ 09 chưa có `graph_hash` cần dựng và xác minh lại. Chưa thử dữ liệu thật, mô hình local, Cloud API, APK hay triển khai. Tích hợp Web của 35, tra cứu độc lập của 32, làm rõ và dọn lượt chờ của 19, 25 nằm ngoài phạm vi.

## Kiểm tra cục bộ

```powershell
uv sync --locked --python 3.12
uv lock --check
uv run --locked pytest -sv tests/builder/test_release.py
uv run --locked pytest -v
uv run --locked ruff check src tests
uv run --locked ruff format --check src tests
uv run --locked mypy src tests
npm --prefix client ci --no-audit
uv run --locked python src/export_openapi.py
npm --prefix client run generate
npm --prefix client run lint
npm --prefix client run build
node --test client/tests/*.unit.ts client/tests/*.test.ts
```

Pytest cuối **281/281** trong 631,68 giây, 0 lỗi, 0 bỏ qua. Đối chiếu JUnit gồm 115 ca API, 86 ca Builder (18 tiếp nhận, 58 staging, 10 chuyển release), 38 ca CI cục bộ (import, chẩn đoán và các lớp image), 42 ca Decision Policy. Cập nhật kiểm thử nâng cấp từ 003 để đối chiếu nguyên dữ liệu cũ cùng cột `draining=false` mới. Đã kiểm lại cả luồng hủy trước khi hàm nhận run trả về, SSE vẫn có `run.started` trước `run.cancelled`.

Chromium 11/11 trong 27,8 giây. Chạy bản sao tạm của [script test Web](../../../../deploy/test-web.ps1) trên project thử riêng ở 9443, đặt `VITE_UI_PREVIEW=0`, chỉ chạy `npm --prefix client test -- audit38.spec.ts`. Kiểm lọc hai hành động mới qua request ID. Đã dọn stack thử và bí mật tạm. Node 21/21. OpenAPI, SDK, TypeScript, Vite, ESLint, uv lock, Ruff và mypy strict qua. Vite cảnh báo chỉ thị `use client` của lucide-react. Chưa chạy toàn bộ Playwright hoặc CI GitHub.

## Review độc lập

- **Standards.** Thay mock toàn bộ AI bằng Runtime thật và adapter chat giả. Trước khi tắt, kiểm ID database của container, ghi lỗi dạng JSON có request ID. Không lấy khóa độc quyền cho yêu cầu sai trạng thái. Dọn đích khi rollback thất bại.
- **Spec.** Tái hiện yêu cầu gửi đồng thời với chuyển bị 500 do thứ tự khóa. Dùng khóa chia sẻ khi kiểm lại phiên ADMIN. Thử trỏ cấu hình đích cũ sang active, kiểm không tắt nhầm. Bổ sung trường hợp hủy khi adapter chưa thoát, lỗi build và đối soát đích rảnh sau khi API khởi động.
- **Lần 2 trước merge.** Hai reviewer độc lập, không có Blocking. Standards nêu việc nhả `draining` nằm ngoài registry, đã chuyển vào `registry.release_run`. Spec nêu thời gian rollback lệch kỳ vọng CONFIRMED, đã ghi K-21 để tác giả quyết. Sửa thêm thông báo 409 khi GraphLock bận, bổ sung mã lỗi 409 và 503 còn thiếu trong API_DESIGN, thêm kiểm thử cho release thiếu `graph_hash` và quyền Builder. Còn để ngỏ: `needs_review` theo release không tự xóa khi release đó được rollback trở lại; tên trường `activated_at`, `retired_at` ở DATABASE_DESIGN là khái niệm, bản cài đặt dùng `staging.history[]`.
