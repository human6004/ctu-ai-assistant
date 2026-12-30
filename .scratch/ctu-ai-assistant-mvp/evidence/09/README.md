# Ticket 09 · Xác minh và duyệt nội dung Graph Release

24/12/2026 · [Ticket 09](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/09-xac-minh-va-phe-duyet-release.md) · [Hợp đồng REST](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/docs/API_DESIGN.md#xác-minh-và-duyệt-nội-dung-ở-ticket-09) · [Trích kết quả REST](reports.json)

Nhánh `codex/09-verify` từ master `4dccb834468d63f276d2f60bc76ecee3684e443c`. Ticket 07 là phụ thuộc trực tiếp. Dùng lại job, quyền và tiếp nhận của [06](../06/README.md), GraphLock, manifest, vector và staging của [07](../07/README.md), quan hệ và tám mẫu đọc của [08](../08/README.md).

## Kết quả cục bộ

- Pytest 268/268 trong 382 giây. JUnit ghi nhận 73 ca Builder, gồm 18 ca mới của 09. Đã chạy kiểm tra import, HTTP/SSE và các lớp image production.
- `uv lock --check`, Ruff lint, format, mypy strict, ESLint, xuất OpenAPI, sinh SDK, TypeScript và Vite đều qua. Node 21/21.
- Chromium 9/9 ca Audit Log trong 31,6 giây trên Compose thử với bản Web production. Đã lọc yêu cầu duyệt bị từ chối theo hành động, loại đối tượng và request ID. Chỉ bổ sung nhãn để Audit Log hiểu hành động mới từ SDK. Chưa chạy toàn bộ Playwright, APK hay CI trên GitHub.

## Cách kiểm

[Kiểm thử](../../../../tests/builder/test_staging.py) dùng PostgreSQL 17.11, Neo4j 5.26 Community thật trong Testcontainers, thư mục tạm và embedding giả. S2 chạy `registry.enqueue → worker.run_once → worker.stage → worker.verify_release`. Bước cuối nhận job ở `Readback`, lấy lại GraphLock và kiểm đích trước khi đọc. S1 dùng FastAPI TestClient với tài khoản đã đồng ý điều khoản, kết nối PostgreSQL bằng role API. Worker dùng role Builder riêng.

```powershell
uv sync --locked --python 3.12
uv run --locked pytest -v tests/builder/test_staging.py -k "test_verify_ or test_release_approval or test_approval_is_atomic"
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

Chạy [Playwright Audit Log](../../../../client/tests/audit38.spec.ts) theo [cách dựng Compose thử của 38](../38/README.md), đặt `VITE_UI_PREVIEW=0`, dùng cổng 9443 và chỉ chạy `npm --prefix client test -- audit38.spec.ts`. Đã hủy stack thử cùng volume và các tệp bí mật tạm.

## Đối chiếu từng AC

1. **Toàn vẹn và F-06.** `test_verify_first_release`, `test_verify_corruption`, `test_verify_indexes`. Đối chiếu toàn bộ thuộc tính, định danh, nhãn, hướng và hai đầu cạnh với GraphPlan. Tháo nguồn, sửa nguyên văn, sửa hash trên cạnh, thay vector cùng chiều, xóa mốc kết thúc tạo chồng lấn, thêm node đều dẫn tới `Failed`. Kiểm cả cấu hình và trạng thái index. Đã thử xóa index và tạo lại với analyzer `english`. Với `standard-no-stop-words`, tìm thấy “hồ”, cụm “hồ sơ”, “và” và “the”, không khớp “ho”. Chưa ép Neo4j giữ trạng thái `POPULATING` hay `FAILED` trong lúc đọc.
2. **Tám câu hỏi.** `test_verify_questions`, `test_verify_basis_requires_correct_validity` và `test_rel_questions`. [Builder](../../../../src/ctu_assistant/builder/verify.py) lấy mẫu có ngày từ GraphPlan, so kết quả [truy vấn đăng ký](../../../../src/ctu_assistant/graph/queries.py) với dữ kiện dự kiến và nguồn. Đổi ngày hiệu lực của văn bản căn cứ làm câu `bases` sai. Đổi nguyên văn hoặc bỏ nguồn làm câu `version` sai. Kết quả từng mẫu ở dưới.
3. **Điều kiện Verified.** `test_verify_descriptor_must_match_job`, `test_verify_missing_baseline_preserves_active` và các ca AC1–2. Tính lại kế hoạch từ snapshot và cấu hình đã chụp. Sai hash kế hoạch, sai kết quả mẫu, lỗi toàn vẹn hoặc thiếu manifest active đều chặn xác minh. Con trỏ cũ giữ nguyên. Không yêu cầu runtime P3–P4 hay điểm benchmark I-04.
4. **Diff và descriptor.** `test_verify_first_release`, `test_verify_diff`, `test_rebuild_preserves_logical_plan_and_records_release`. Lần đầu mốc null, một văn bản và một phiên bản mới. Lần hai trên hai Neo4j riêng, fixture đặt con trỏ mốc bằng tài khoản thiết lập. Builder chỉ nhận driver đích rảnh, so ID với manifest active. Đúng một văn bản, một phiên bản và một tác động mới, mất đúng cạnh `CITES`. Kiểm lại đồ thị và descriptor cũ. Descriptor lưu hash snapshot, plan, manifest, vector, fingerprint schema, Builder, embedding và chiều, full-text, trạng thái index, số node và cạnh, báo cáo, diff và bản chiếu tổ chức tối thiểu.
5. **Phê duyệt.** `test_release_approval`, `test_approval_is_atomic`. ADMIN và LEGAL_OFFICER duyệt riêng thành công. USER nhận 403, ID không tồn tại 404, Readback, Failed và duyệt trùng 409. Hai yêu cầu đồng thời nhận một 200 và một 409. Ép audit thất bại trả 500 và giữ nguyên Verified. Đọc lại dấu người, thời gian và audit theo request ID. [PostgreSQL](../../../../migrations/008_verification.sql) chặn role Builder sửa descriptor đã xác minh, tự đặt Approved hoặc gọi hàm duyệt. Kiểm bổ sung ngoài pytest trên DB thử đã duyệt, chạy lại bootstrap vẫn giữ nguyên kết quả và từ chối duyệt lại.

## Phạm vi tám câu hỏi

- Fixture 07 có 6 node, 9 cạnh. `version` đạt với TEST/1 ngày 02/01/2026. Bảy câu `effects`, `bases`, `application`, `responsibility`, `comparison`, `transition`, `functions` đều `unchecked / missing_data`.
- Fixture 08 có 44 node, 94 cạnh. Đạt 8/8 mẫu, gồm phiên bản và nguồn tạo, tác động, căn cứ, đối tượng và đơn vị, trách nhiệm bước, quy định chung và riêng, chuyển tiếp và chức năng theo ngày. Mỗi câu kiểm một mẫu đủ dữ kiện. Đây là kiểm hành vi trên fixture, chưa nghiệm thu schema trên văn bản thật.
- [reports.json](reports.json) trích trường trạng thái, lỗi, số lượng và kết quả từng câu qua GET trong bốn lượt bổ sung. Lượt `missing_query` tạm bỏ `functions` khỏi danh sách truy vấn trong tiến trình thử sau Readback của fixture tối thiểu, rồi khôi phục. Kết quả `unchecked / missing_query`, không tính đạt. Lượt `invalid_vector` thay vector bằng một phần tử, nhận Failed dù câu phiên bản vẫn đúng.

## Review độc lập và sửa lỗi

Review hai hướng Standards và Spec không có lỗi chặn. Ba lỗi trong phạm vi 09 được tái hiện bằng test đỏ, sửa tối thiểu rồi chạy lại.

- Duyệt chạy song song với giao dịch gán lại đích chưa commit vẫn thành công. Hàm `app.approve_release` nay khóa dòng `graph_targets` bằng `FOR SHARE`, nên phải chờ giao dịch kia rồi trả 409. Ca `test_approval_waits_for_target_reassignment`.
- Staging có `id` dạng danh sách làm `TypeError` thoát ra, job kẹt ở `Readback`. Worker nay ghi `verification_failed` và chuyển `Failed`. Ca mới trong `test_verify_corruption`.
- Thay ràng buộc `entity_id` bằng index thường cùng tên vẫn qua xác minh. Builder nay so cả `owningConstraint`. Ca mới trong `test_verify_indexes`.

Pytest 271/271, Ruff lint, format và mypy strict qua sau khi sửa.

Chuyển cho 10: bản `Approved` vẫn có thể bị job dựng sau gán lại đích và ghi đè. Kích hoạt phải kiểm `graph_targets.job_id` của release dưới GraphLock trước khi chuyển con trỏ.

## Ranh giới bàn giao

Giữ B-01 và quy ước biên ngày thực tế ở trạng thái hiện hành. Dùng quy ước thử của 07–08. Bản chiếu dùng khóa tổ chức đã xác minh, hoặc ID node cho đơn vị ban hành tối thiểu. Chuẩn hóa org_id thuộc 13. Diff liệt kê ID mới và ID cạnh mất, không so sánh ngữ nghĩa. Worker thử gọi từng bước riêng. Không kết nối dataset thật, model local hay Cloud API. Kích hoạt và rollback thuộc 10, nghiệm thu tập thật thuộc 14, tích hợp màn hình kiểm tra và duyệt thuộc 34–35.
