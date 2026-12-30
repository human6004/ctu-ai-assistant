# Ticket 06 · Nghiệm thu tiếp nhận snapshot thử

Ngày 23/12/2026, nhánh `codex/06-snapshot` từ `5a33135`. Điều kiện đầu vào [01](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/01-dang-nhap-web.md) đã hoàn tất. [Ticket](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/06-kiem-tra-snapshot-thu.md) · [API](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/docs/API_DESIGN.md#tiếp-nhận-snapshot-thử-ở-ticket-06) · [Kiểm thử hai seam](../../../../tests/builder/test_intake.py).

## Chạy lại

Cần Docker và Python 3.12 qua uv. Từ gốc repo chạy

```powershell
uv sync --locked --python 3.12
uv run --locked pytest -v tests/builder
```

TestClient gửi yêu cầu Web tới FastAPI bằng phiên thật. Testcontainers tạo PostgreSQL 17.11 riêng và chạy bootstrap đến [migration 006](../../../../migrations/006_build_jobs.sql). Chỉ chủ kho thử cấp mật khẩu ngẫu nhiên cho `ctu_builder`. Mặc định role không đăng nhập được, registry không có snapshot hay cấu hình dựng sẵn.

[Adapter thử](../../../../tests/fixtures/intake.py) chạy [worker](../../../../src/ctu_assistant/worker.py) trong tiến trình Python riêng, nhận kết nối thử qua stdin và thư mục tạm. Ca tranh việc dùng hai lời gọi worker đồng thời với hai kết nối riêng. Mỗi ca đối chiếu qua API hoặc registry, không chạy model hay Neo4j.

## Kết quả đối chiếu

| AC | Hành vi đã kiểm | Ca tiêu biểu trong `tests/builder` |
|---|---|---|
| 1 | ADMIN và LEGAL_OFFICER nhận 202. Thiếu phiên 401, USER tạo và đọc 403. Trường đường dẫn, đích, cấu hình bị từ chối 422. Đích bận 409. Đổi phiên bản sau enqueue không đổi job. Audit ghi UUID người, đối tượng, thời điểm, kết quả và mã yêu cầu. Ép lỗi ghi audit thành công làm rollback job, ghi failure và cho gửi lại. | `job_access`, `dispatch_pins`, `first_job`, `failed_audit` |
| 2 | Hai worker tranh một job trả đúng một lần nhận và một lần hết việc. Tiến độ `checking` đã nhìn thấy qua REST, kết nối khác lấy được khóa `FOR UPDATE NOWAIT` ngay trong lúc kiểm. Builder bị từ chối đọc tài khoản, tin nhắn và audit, đổi cấu hình, đổi đích hoặc xóa job. | `only_one_worker`, `worker_cannot_read` |
| 3 | Hai bản ghi hợp lệ cho `Validated`. Lỗi hash, thiếu trường, tham chiếu hỏng, khoảng đảo, phần tử sai kiểu và mã trùng cho `Failed` kèm vị trí. Không có bản ghi được chuyển tiếp khi lỗi. So lại toàn bộ byte tệp và cặp đích, UUID active sau xử lý. | `worker_validates`, `report_locates`, `corrupt_source`, `invalid_record`, `duplicate_keys` |
| 4 | Chỉ quyền phổ biến toàn bộ mới được nhận. Tách lý do hạn chế và chưa rõ quyền. So sánh JSONB với báo cáo REST. Chỉ số hiệu, trích yếu được phép mới được giữ. Không lưu mã đích bị loại. Không tạo ACL. | `rights_are_checked`, `malformed_public_metadata` |
| 5 | Dữ liệu cá nhân, hội thoại, memory, phản hồi và trường lạ trong đơn vị đều bị chặn. Không trả giá trị hay tên trường lạ. Tệp tạm và container được hủy sau test. Không gắn volume phục vụ, không sao lưu, không có adapter Cloud API. | `private_inputs`, `worker_cannot_read`, [quét các lớp image](../../../../tests/ci/test_images.py) với dấu `CTU06-ONLY-IN-TESTS` |

Ví dụ kết quả đã so khớp qua REST và PostgreSQL khi một bản ghi được nhận, ba bản ghi bị loại, một tham chiếu trỏ tới đích bị loại

```json
{
  "accepted": [1],
  "excluded": [
    {"record": 2, "reason": "restricted", "metadata": {"number": "TEST/2", "title": "Văn bản thử 2"}},
    {"record": 3, "reason": "unknown", "metadata": null},
    {"record": 4, "reason": "unknown", "metadata": null}
  ],
  "omitted_references": [{"record": 1, "position": 1}],
  "errors": []
}
```

## Review

Hai lượt rà độc lập trên diff và tệp mới so với `5a33135`, sau đó đọc lại bản sửa.

- **Standards** · Đã tách tham chiếu có đích bị loại khỏi lỗi đích không tồn tại, giữ vị trí từng phần tử hỏng, hỗ trợ chưa có active, đồng bộ bộ lọc audit trong tài liệu và gom các khai báo lặp.
- **Spec** · Đã tái hiện và sửa trường hợp metadata chứa U+0000 làm PostgreSQL từ chối JSONB và trường hợp phần tử null làm mất lỗi của bản ghi tiếp theo. Các ca hồi quy đã qua. Cả hai lượt đọc lại không còn điểm chặn.

### Review cuối so với `5a33135`

- **Standards.** Tái hiện việc tự đổi `0` và `"0"` thành 01/01/1970. Ca `numeric_dates` trượt trước sửa, qua sau sửa. Bản ghi có ngày dạng timestamp bị báo lỗi tại trường tương ứng. Tài liệu audit đã ghi rõ yêu cầu sai schema bị từ chối trước khi tạo job dùng đối tượng `build_job`.
- **Spec Compliance.** Với JSON thử có cùng khóa hai lần, bộ giải mã giữ giá trị cuối. Đảo thứ tự khai báo làm đổi quyền. Hai ca `conflicting_permissions` tái hiện bản ghi hạn chế được nhận và metadata bị công bố sai. Adapter thử từ chối khóa trùng trong manifest, trả `Failed` và `invalid_manifest`. Hai ca đều qua, không lưu nội dung hay metadata. Bản ghi có quyền hạn chế hoặc chưa rõ trong manifest hợp lệ vẫn được phân loại riêng.
- Hai hướng đã đọc lại bản sửa, không còn điểm chặn. Đối chiếu quyền trực tiếp trên PostgreSQL thử cho thấy cả API và Builder đều không thể thay đổi snapshot, hash và đích của job hay con trỏ active.

## Kiểm tra hồi quy

- `uv run --locked pytest -q tests/builder` đạt 18/18, gồm ba ca mới về ngày và quyền mâu thuẫn.
- `uv run --locked pytest -q` đạt 171/171 trong 262,62 giây, gồm HTTP/SSE, migration, Builder, import và quét các lớp image API, proxy.
- Kiểm bổ sung trên PostgreSQL cô lập, 12 vòng. Mỗi vòng hai phiên ADMIN và LEGAL_OFFICER cùng yêu cầu tạo job lên một đích, nhận 202 và 409 cùng hai sự kiện audit tương ứng. Hai worker chạy đồng thời, chỉ một nhận việc. Cả 12 vòng đều có đúng một job Validated và giữ nguyên active.
- Ruff check, Ruff format và mypy strict qua trên 26 tệp. Sinh lại OpenAPI và SDK, ESLint, TypeScript, Vite và 21/21 test Node qua.
- `deploy/test-web.ps1` đạt 221/221 trong 15,2 phút trên cổng 9443. Preview chạy với mã Web và API cuối. Các sửa đổi sau khi bắt đầu lượt này chỉ ảnh hưởng worker, fixture, kiểm thử Python và tài liệu.

### Đối chiếu Playwright production

[Ticket 30](../30/README.md) chạy bốn nhóm theo [lệnh Ticket 38](../38/README.md#chạy-lại). Lệnh trước review `npm --prefix client test -- audit38.spec.ts production04.spec.ts shell.spec.ts --list` chỉ liệt kê 15 ca, gồm 7 ca shell/production và 8 ca audit. Thiếu 9 ca chat/USER và 6 ca tài khoản do chọn tệp. Diff so với Ticket 30 giữ nguyên các ca cũ, chỉ thêm [ca lọc tác vụ Builder](../../../../client/tests/audit38.spec.ts) theo hành động, đối tượng và mã yêu cầu.

Chạy lại bốn nhóm trên Compose thử với `VITE_UI_PREVIEW=0`, giữ hạn mức 120/IP và 60/tài khoản, nghỉ 62 giây giữa các nhóm. Đã đối chiếu 113 tệp đầu vào, chỉ đổi cổng 9443 thành 13443 trong bản sao kiểm thử để chạy song song với preview.

```powershell
npm --prefix client test -- shell.spec.ts production04.spec.ts
Start-Sleep -Seconds 62
npm --prefix client test -- user.spec.ts chat.spec.ts --grep '04 · mất (create|send) |Review52 E1 E2|Race52 E4|Guard52 E3 E6'
Start-Sleep -Seconds 62
npm --prefix client test -- accounts29.spec.ts
Start-Sleep -Seconds 62
npm --prefix client test -- audit38.spec.ts
```

Kết quả 7/7, 9/9, 6/6 và 8/8. Tổng cộng 30 tên ca riêng biệt, gồm đủ 29 ca cũ và một ca mới. Đã dọn hai project Compose thử, giữ nguyên dịch vụ 8443.

## Giới hạn

Dữ liệu tổng hợp chỉ chứng minh hành vi tiếp nhận. B-01 vẫn TBD. Bộ thử kiểm trường dữ liệu và quyền truy cập kho, chưa xác minh nội dung tự do của văn bản thật. Worker xử lý một job mỗi lần gọi. Chưa có cơ chế tự thu hồi job nếu tiến trình bị dừng đột ngột sau claim. Không có upload, GraphPlan, embedding, ghi đồ thị, adapter thật hay màn vận hành release. Phạm vi Web chỉ gồm nhãn và lọc sự kiện trên Audit Log hiện có.
