# Ticket 07 · Điều khoản trên staging

Ngày 24/12/2026 · `codex/07-staging` từ `a7e95d7`. [Ticket 06](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/06-kiem-tra-snapshot-thu.md) đã hoàn tất trên master tại `5f8d8a8`. [Ticket 07](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/07-dung-dieu-khoan-tren-staging.md) dừng ở Readback.

## Chạy lại S2

```powershell
uv sync --locked --python 3.12
uv run --locked pytest -v tests/builder
```

[Testcontainers](../../../../tests/builder/test_staging.py) tạo PostgreSQL 17.11 và Neo4j 5.26 Community riêng. Tệp nằm trong thư mục tạm. Adapter [đọc snapshot](../../../../tests/fixtures/intake.py) và [embedding giả](../../../../tests/fakes/embedding.py) chỉ có trong test. Bộ thử dùng Neo4j Python Driver 6.4.1. Không cần dịch vụ phục vụ người dùng, GPU, tài khoản Cloud hoặc dataset.

[Migration 007](../../../../migrations/007_staging.sql) không tạo sẵn kết nối. Fixture đăng ký mã database Neo4j, đặt cấu hình embedding ở server trước khi gọi `registry.enqueue`. [Worker](../../../../src/ctu_assistant/worker.py) chạy `run_once` của 06, sau đó `stage` nhận ID job, adapter và ánh xạ đích của worker. Kết quả đi qua [registry](../../../../src/ctu_assistant/registry.py) và [GET job](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/docs/API_DESIGN.md#tiếp-nhận-snapshot-thử-ở-ticket-06). Chỉ cấp quyền ghi trên instance staging dành riêng cho Builder. Worker xóa dữ liệu trên đích này theo lô khi dựng lại.

## Kết quả theo AC

| AC | Quan sát trên dữ liệu thử | Ca trong `test_staging.py` |
|---|---|---|
| 1 | Bản trùng được gộp. Điều 1 đổi thành Điều 3, giữ một LegalUnit và hai phiên bản. Đối chiếu đúng tệp và đoạn của lần ban hành, lần sửa đổi đã xác minh. Chặn thiếu khóa, sai offset, tác động chưa xác minh hoặc trước ngày gốc. Giữ khoảng trống khi bản trước hết hiệu lực sớm. | `version_history`, `identical_document`, `contradictory_or_incomplete` |
| 2 | Quyết định và quy chế có hai ID, chung hồ sơ và tệp, khác trang, nối PROMULGATES. Quy chế không có số vẫn để trống. Đã kiểm căn cứ riêng, kế thừa, thiếu căn cứ và điều khoản riêng chưa rõ ngày. Giữ ngày kết thúc riêng. | `attached_regulation` |
| 3 | Hai job khác release, cùng plan hash và manifest ID/hash. Đối chiếu số lượng và ID đọc lại, trường truy nguyên, ràng buộc entity_id, index ONLINE và Organization của cơ quan ban hành. Thử thay unit_text bằng index sai trường rồi dựng lại và tìm “học”. | `rebuild_preserves`, `old_index` |
| 4 | Hai nội dung, dựng lại, đổi một nội dung, đổi model, đổi số chiều rồi đổi chuẩn hóa. Lần lượt nhúng mới 2, 0, 1, 2, 2, 2. Vector index chỉ trả hai bản được phép. Đầu vào bị loại không vào adapter, đồ thị hay index. Sai chiều, thiếu vector, lỗi adapter hoặc lệch profile đều Failed trước khi sửa staging. | `vectors_follow`, `shared_text`, `embedding_failure` |
| 5 | Một writer giữ khóa phiên PostgreSQL theo đích. Worker thứ hai và thao tác kích hoạt bị chặn trong khi nhúng, hàng job vẫn khóa được bằng NOWAIT. Từ Writing, thử mất quyền, active, run giữ, sai database và tiếp tục hợp lệ. Ép vi phạm unique ở Neo4j, cả lô phiên bản rollback và số quan hệ bằng 0. | `graph_lock`, `interrupted_job`, `database_rejects`, `node_readback` |

### Thử can thiệp giữa các lô

Chạy riêng trên hai container tạm. Một văn bản có 385 điều khoản, mỗi trang một đoạn UTF-8. Trong lúc worker chạy, một kết nối Neo4j khác xóa LegalDocument vừa xuất hiện. Đọc lại 1.157 trên 1.158 node, job Failed với `node_readback`, đếm được 0 quan hệ. Gửi lại cùng manifest ở job mới trên cùng đích và kho tạm. Readback có 1.158 node, 3.081 quan hệ, dùng lại 385 vector. Cả hai lần có plan hash `c28a854d74cdaf09853504238e06f43171e55f8b84807bd44cc6f7dbb7514377`. Thử quy mô này tách khỏi CI. CI giữ ca `relationships_wait_for_complete_node_readback` xóa node giữa hai lô và chờ `node_readback` với 0 quan hệ.

## Quy ước thử và giới hạn

- [GraphPlan](../../../../src/ctu_assistant/builder/plan.py) dùng loại, cơ quan, số hiệu và năm để đối chiếu văn bản có số. Văn bản không số dùng loại và khóa nguồn. Trùng khóa bản ghi đầu vào vẫn bị chặn tại 06. Khóa điều khoản phải ổn định từ nguồn thử. Tệp thử phân trang bằng form feed, offset byte bắt đầu từ 0 trên trang, phải chỉ rõ nếu đoạn xuất hiện nhiều lần. Dữ liệu thật, OCR và hợp đồng B-01 vẫn để ngỏ.
- [Writer](../../../../src/ctu_assistant/builder/writer.py) ghi tối đa 128 phần tử mỗi lô, kiểm tập ID node trước quan hệ. Lô trước có thể còn lại sau lỗi. Khi tiếp tục một job gián đoạn, worker kiểm quyền và dựng lại toàn bộ. Job đã Failed cần yêu cầu mới. Chưa có giao dịch phân tán giữa PostgreSQL và Neo4j.
- ID, schema và cấu hình vật lý là quy ước thử. Không kết luận về chất lượng embedding thật, chuyển đích, xác minh toàn vẹn hay phát hành. Không mở rộng sang lịch sử tổ chức, quan hệ của 08 hoặc phê duyệt của 09.

## Rà soát

Review độc lập lần cuối tách hai trục quy ước và spec. Sửa `reused` đếm nhầm khi hai phiên bản cùng nguyên văn, nay chỉ tính vector lấy từ cache. Thêm ca CI cho chốt đọc lại node trước quan hệ.

Đã đọc diff và tệp mới so với `a7e95d7`. Rà theo quy ước repo và theo spec. Đã bỏ khóa dự phòng theo số điều, giữ ngày hết hiệu lực và căn cứ riêng, sửa tiến độ, tạo lại index do Builder quản lý và công bố tệp theo hash sau khi ghi xong. Các ca hồi quy nằm trong bộ S2 ở trên.

### Kiểm hồi quy

- API thử với LEGAL_OFFICER trả 202. Đặt cấu hình server về null sau khi tạo job, worker vẫn dùng profile đã chụp. GET trả Readback và finished, không lộ nguyên văn. Cả entity_id, unit_text và unit_vector đều ONLINE. Gọi lại job Readback không ghi tiếp. Cài lại migration giữ báo cáo và cặp đích, UUID active.
- `uv run --locked ruff check src tests`, `ruff format --check src tests` và `mypy src tests` qua trên 34 tệp Python.
- Sinh OpenAPI và SDK, TypeScript, Vite, ESLint qua. Node 21/21. Vite cảnh báo `MODULE_LEVEL_DIRECTIVE` ở `lucide-react`. Không đổi UI, không chạy Playwright hoặc APK.
- `uv run --locked pytest -q` đạt 240/240 trong 261,36 giây. Builder đạt 45/45, gồm 18 ca tiếp nhận và 27 ca staging. Bộ pytest có kiểm migration, ranh giới import và image API, proxy.
