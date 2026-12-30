# Ticket 05 · CI lượt hỏi

**done · Đạt 4/4 tiêu chí.** [Ticket và bốn tiêu chí gốc](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/05-ci-luot-hoi.md#tiêu-chí-nghiệm-thu) · [Workflow](../../../../.github/workflows/ci.yml) · [Dependabot](../../../../.github/dependabot.yml)

## Đầu vào và phạm vi

Đã đối chiếu `git ls-remote origin refs/heads/master` với `git rev-parse origin/master`. Cùng mốc `54f7ada0e40eed4c2e5f2a515fa255dd9ea5bf8a`, PR #10. Worktree mới sạch trên `codex/05-ci-luot-hoi`. 01, 02, 04 đã done. UI First 51–55 đã đóng qua #9. 05 chỉ phụ thuộc 02. 03 còn chờ model local. Không cần dataset thật.

- **CONFIRMED** theo J-04, ADR-0004 và Testing Decisions. GitHub Actions trên push và pull request. Kiểm hướng import, giữ API và Builder tách tiến trình. Kiểm hành vi tại seam 1 bằng HTTP/SSE. Không CD, đẩy image, tải LLM, chạy benchmark hay gọi API suy luận thương mại.
- **Thiết kế đã duyệt cho 05** gồm ba job độc lập. Lỗi registry khi audit vẫn để hai job còn lại trả kết quả. Mỗi job dùng runner Ubuntu riêng, chỉ đọc nội dung repo. Playwright chạy riêng khi hồi quy local.
- **PROPOSED** theo CODEBASE_DESIGN. Import Linter là ứng viên. 05 dùng `ast`, `resolve_name` và `graphlib` có sẵn để kiểm cả tên chưa có module, không thêm package Python hoặc module ứng dụng rỗng. Tự động hóa toàn bộ J1–J7 vẫn mang nhãn đề xuất.
- **TBD / DEFERRED**. Chưa chọn công cụ chung cho mọi ca giao diện, hợp đồng dataset thật, model cụ thể hoặc benchmark. Không dùng chúng làm điều kiện cho 05.

## Sơ đồ job

```text
push / pull_request
├─ quality      Ruff + mypy → npm ci + ESLint → FastAPI → OpenAPI → SDK → tsc + Vite → Node
├─ integration  pytest → REST/SSE + import + docker build (api, proxy) + kiểm lớp image
└─ audit        uv.lock → pip-audit và client/package-lock.json → npm audit

Dependabot hằng tuần    uv / npm / github-actions / docker
```

## Đối chiếu nghiệm thu

Thứ tự theo [nguyên văn trong ticket](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/05-ci-luot-hoi.md#tiêu-chí-nghiệm-thu). Kết quả local và GitHub được ghi riêng.

| TC | Triển khai | Kiểm thử | Bằng chứng cần đối chiếu |
|---|---|---|---|
| 1 | Ba job trên, ESLint cho TypeScript/TSX, CLI đã có và Dependabot | Sinh mới SDK, biên dịch client thật, pytest, hai target Docker, audit cả dev | Push và PR đều đạt 3/3 job. Dependabot đạt kiểm schema. |
| 2 | [Kiểm import](../../../../tests/ci/test_imports.py) và client phụ thuộc kiểu, phương thức SDK | Đổi operation ID, thử import cấm, vòng, alias, import tương đối, phụ thuộc bắc cầu và gói cha | TS2339, forbidden import, CycleError. Khôi phục và kiểm ca đúng. |
| 3 | [Identity](../../../../tests/api/test_identity.py), [hội thoại](../../../../tests/api/test_conversations.py), PostgreSQL 17.11, Caddy, API và [adapter thử](../../../../tests/fakes/service.py) | Dùng testcontainers với context manager, mật khẩu và khóa sinh trong test. Ép lỗi khi stack đang chạy | Đã đối chiếu container, network, volume sau lỗi. P1 chưa có ca cần Neo4j hoặc File Storage. |
| 4 | [.dockerignore](../../../../.dockerignore), [hai image production](../../../../tests/ci/test_images.py) | Duyệt cấu hình, lịch sử và từng lớp từ docker image save. Kiểm đường dẫn, dấu hiệu mẫu, adapter, khóa riêng và chuỗi gán bí mật | Hai bản mặc định đạt. Bản ép preview bị loại. Không tạo workflow model hoặc benchmark. |

## Baseline trước khi sửa mã

Windows, Python 3.12.10, uv 0.13.0, Node 24.15.0, npm 11.12.1, Docker Engine 29.10.1. Repo chưa có workflow, cấu hình Dependabot, lệnh ESLint hay test import và image riêng.

- `uv sync --locked --python 3.12`, `uv lock --check`, Ruff check và format, mypy 14 tệp đạt. `uv run --locked pytest -q` đạt 68/68 trong 111,49 giây.
- `npm --prefix client ci`, xuất OpenAPI, sinh SDK, tsc và Vite đạt. Node 19/19. Hai cảnh báo MODULE_LEVEL_DIRECTIVE từ lucide-react. Build Docker qua hai target api và proxy đạt. npm audit và pip-audit trên các phiên bản khóa không báo lỗ hổng đã biết.
- Playwright Compose preview ban đầu **181/183** trong 7,8 phút. ADMIN tại `admin.spec.ts:437` mất nút trở về Quản trị sau tải lại ở dòng 466. Ảnh chụp trạng thái trang cho thấy phiên ADMIN còn hoạt động và menu Quản trị hiện lại. Worker thoát `3221226505` ở ca LEGAL_OFFICER tại `identity.spec.ts:220`. Chưa kết luận nguyên nhân. Stack, volume, tag image và secret tạm được dọn. Không sửa nghiệp vụ hoặc assertion.

## Thử lỗi trong bản sao tạm

1. Đổi `operation_id="sendMessage"` thành `sendMessageBroken` trong bản sao của `backend/conversations.py`. Xuất lại OpenAPI rồi sinh SDK thành công. `npm --prefix client run typecheck` thoát 2 tại `src/transport/chat.ts(32,62)`, `TS2339: Property 'sendMessage' does not exist`. Khôi phục tên, xuất và sinh lại, tsc thoát 0. OpenAPI và SDK là đầu ra được Git bỏ qua.
2. Thêm `from ..ai import runtime as engine` vào bản sao `backend/identity.py`. `test_application_imports` thoát 1 vì phụ thuộc AI nội bộ. Thay bằng `from . import conversations` gây `graphlib.CycleError` với vòng identity → conversations → identity. Ca hợp lệ dùng ai.public vẫn đạt.
3. Trong bản sao của bộ API, cố tình đòi HTTP 999 sau khi đăng nhập. `assert 200 == 999` làm pytest thoát 1. Sau khi tiến trình kết thúc, so tập ID trước/sau, không còn container testcontainers, mạng hay volume mới. Test này chỉ chạy ở bản tạm.
4. Đổi mặc định Docker build sang `VITE_UI_PREVIEW=1` trong bản sao. Kiểm proxy thoát 1 với `unsafe file or metadata: srv/assets/Admin-Bvq2FJXl.js`. Đã gỡ tag thử và xóa các bản sao. Không dùng secret thật.
5. Đặt chuỗi mật khẩu giả vào `settings.py` trong bản sao, build target api. Kiểm image thoát 1 với `unsafe file or metadata: app/src/ctu_assistant/settings.py`. Log chỉ nêu đường dẫn. Đã gỡ tag và bản sao.

## Kiểm tra sau sửa

- `uv sync --locked --python 3.12`, Ruff check và format, mypy 16 tệp đạt. [Quy trình chạy local](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/README.md) giữ nguyên các lệnh sinh hợp đồng của 02 và bộ API của 01, 02, 04.
- `npm --prefix client ci --no-audit`, ESLint 0 cảnh báo, xuất OpenAPI từ FastAPI, sinh SDK, TypeScript strict và Vite đạt. Hai cảnh báo directive của lucide-react giống baseline. Node 19/19, không skip.
- `uv export --locked --no-emit-project` giữ hash và phụ thuộc dev. pip-audit 2.10.1 với `--strict --disable-pip --require-hashes` và npm audit đều báo 0 lỗ hổng đã biết tại thời điểm chạy. Không tắt lỗi audit.
- `uv run --locked pytest -v` đạt **103/103** trong 123,66 giây. Identity 18, hội thoại 50, import 19, image 16 (14 mẫu bị chặn và 2 target build thật). Không bỏ test. API và proxy build theo `docker build --quiet --target <target> -f deploy/Dockerfile .`, không gắn tag phát hành.
- `actionlint` 1.7.12 và `git diff --check` đạt. `check-jsonschema` kiểm [schema Dependabot v2](https://www.schemastore.org/dependabot-2.0.json) và [schema workflow](https://www.schemastore.org/github-workflow.json) đạt. Đã đối chiếu đường dẫn manifest.
- Kiểm bổ sung trong container Linux tạm. Bind mount từ Windows hiển thị quyền 777 làm Ruff báo EXE002. Đối chiếu chỉ mục Git 100644, sao chép vào container và áp quyền 644 ở bản sao. Ruff lint, format, mypy, 19 ca import và xuất OpenAPI đạt. Node 24 Alpine cài sạch, ESLint, sinh SDK, TypeScript, Vite, 19 ca Node và npm audit đạt. Không sửa mode trong repo.

Image API chỉ có binary `uv`. Kiểm bổ sung pip-audit trên Linux bằng `uv tool run` thay lời gọi tắt `uvx` sau khi gặp `uvx: not found`. Không có lỗ hổng đã biết. Job audit cài uv qua setup-uv trên runner riêng.

### Hồi quy Web

`deploy/test-web.ps1` trên project Compose mới, Chromium một worker, **183/183** trong 7,8 phút. Admin 19, Chat 34, Identity 16, Legal 20, Mobile 14, Shell 5 và User 75. Hai ca đã trượt ở baseline đều đạt trong lần chạy đầy đủ này. Chưa chứng minh hai lỗi gián đoạn đã hết. Preview dùng 600/IP và 60/tài khoản mỗi 60 giây như script sẵn có.

Production thử trên hai project Compose riêng, `VITE_UI_PREVIEW=0`, không gắn adapter thử. Đọc lại từ từng container API được 120/IP, 60/tài khoản mỗi 60 giây.

- `npm --prefix client test -- shell.spec.ts production04.spec.ts` đạt **7/7** trong 21,5 giây. Shell 5, kênh Web/Mobile mô phỏng 2.
- `npm --prefix client test -- user.spec.ts chat.spec.ts --grep '04 · mất (create|send) |Review52 E1 E2|Race52 E4|Guard52 E3 E6'` đạt **9/9** trong 19,5 giây. Mất 201/202 trước hoặc sau ghi, điều hướng, F5 và thu hồi phiên. Không cộng hai lượt production vào 183.
- Đã đối chiếu cả bốn ID project Compose của baseline, preview cuối và hai lần production. Không còn container, mạng, volume, tag image hoặc thư mục bí mật của các lần chạy này.

## Standards

Reviewer độc lập tái hiện vòng và phụ thuộc bị bỏ sót qua `__init__.py`, kiểm khóa chữ hoa, lưu ý SDK LangChain và cấu hình setup lặp. Đã xét gói cha, phân biệt symbol với module cùng cấp, chặn SDK, nhận khóa viết hoa và dùng YAML anchor chung cho các bước setup. Vòng review sau phát hiện thêm ca đọc hằng RATE khi gói chưa khởi tạo xong. Đã thêm ca âm RATE và ca dương limits, sửa và kiểm lại. Reviewer xác nhận đóng các phát hiện, kiểm độc lập 19 ca import và 14 mẫu image.

## Spec

Reviewer độc lập tái hiện hai nhóm lỗi, gồm worker hoặc backend nạp phụ thuộc qua gói cha và bí mật viết hoa trong mã Python hoặc JSON. Đã có test đỏ trước sửa và xanh sau sửa. Reviewer kiểm lại các tình huống cũ, ai.public hợp lệ, ba job và hai sự kiện. Không phát hiện mở rộng phạm vi.

## Tệp thay đổi

- Workflow và quét phụ thuộc trong `.github/workflows/ci.yml`, `.github/dependabot.yml`.
- ESLint trong `client/eslint.config.js`, `client/package.json`, `client/package-lock.json`. Chỉ cho phép tham số destructuring rỗng tại `tests/browser.ts` do Playwright yêu cầu. ESLint bỏ qua SDK sinh tự động, TypeScript vẫn kiểm client dùng SDK.
- Đóng gói và kiểm kỹ thuật trong `.dockerignore`, `tests/ci/test_images.py`, `tests/ci/test_imports.py`.
- Hướng dẫn ở `README.md`. Trong `.scratch/ctu-ai-assistant-mvp/` cập nhật `README.md`, `issues/05-ci-luot-hoi.md` và `evidence/05/results.md`.

## Nghiệm thu GitHub Actions · 4/4

[PR #11](https://github.com/human6004/ctu-ai-assistant/pull/11), commit `4c7e6541130341da7dab9c4222ce5663a6e59327`. Cả [push](https://github.com/human6004/ctu-ai-assistant/actions/runs/50951488372) và [pull_request](https://github.com/human6004/ctu-ai-assistant/actions/runs/50951873844) đều đạt ba job `quality`, `integration`, `audit`. Mỗi run đạt 103/103 pytest, 19/19 Node, build và kiểm hai image api, proxy. pip-audit và npm audit không báo lỗ hổng đã biết. Kết hợp các phép thử lỗi local ở trên, đủ bốn tiêu chí của 05.

Cấu hình Dependabot đã qua kiểm schema. Hoạt động cập nhật phiên bản trên nhánh mặc định cần xác minh sau merge.

## Giới hạn và bước trên GitHub

- Phân tích import tĩnh dưới `src/ctu_assistant` không phát hiện mọi cách nạp mã động hoặc truy vấn thực thi. Kiểm quyền dữ liệu qua hành vi ở seam 1. Build kiểm tương thích với client hiện tại, không xác nhận tương thích với mọi phiên bản client cũ.
- Kiểm image theo mẫu đã biết, không bảo đảm tìm được mọi bí mật. Bỏ qua thư viện, binary hệ thống và môi trường Python bên thứ ba tại `usr/lib/`, `usr/local/`, `usr/bin/`, `app/.venv/`. Không in nội dung tệp bị chặn. Không xóa bộ nhớ đệm Docker dùng chung.
- Pytest tự thu nhận các ca mới trong `tests/`. Khi có seam 2 và 3, dùng testcontainers Neo4j theo nhu cầu, File Storage qua `tmp_path`, adapter sau các port tương ứng. Chưa kiểm APK, LLM thật, Graph Release hoặc nguồn pháp lý. Thêm target khi có image ứng dụng mới.
- Các URL trên ứng với commit triển khai trước khi bổ sung bằng chứng. Kiểm lại cả push và pull_request trên HEAD cuối trước khi squash merge. Theo dõi CI trên master và tách kết quả đọc cấu hình Dependabot khỏi bằng chứng job cập nhật đã chạy.
