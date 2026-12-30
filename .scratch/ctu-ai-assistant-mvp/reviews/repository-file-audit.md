# Kiểm toán file CTU AI Assistant

**13/12/2026 · human6004/ctu-ai-assistant · e36e42ce4c7eeaa6a524bc703e92c0e1791472d2**

**Không xóa file.** Có 50 file cache hoặc bytecode có thể tạo lại và 9 ảnh đầu ra trùng byte với bằng chứng 52. Giữ nguyên để tác giả duyệt. Không thấy file tạm từ đợt cập nhật tracker trong hai cây. Không có cơ sở sửa `.gitignore`.

## Phạm vi và cách đếm

- Cây gốc `codex/ui-52-user` có **14.752 file** ngoài metadata Git, gồm 173 tracked (14 modified), 27 untracked và 14.552 ignored. 14 + 26 là bộ cần bảo vệ của 51–52. File mới thứ 27 là [ownership audit](ticket-ownership-audit.md). Index có 173 mục, không có thay đổi staged.
- Đối chiếu `git status` với `git ls-files` theo từng nhóm, `git check-ignore -v` cho toàn bộ 14.552 đường dẫn bị bỏ qua, duyệt tên file trên đĩa và `git clean -ndx` chỉ xem trước. Hai tập tên trên đĩa và Git khớp. Không duyệt dữ liệu trong dataset hay nội dung bí mật. Không mở từng file thư viện hoặc đánh giá an toàn mã của bên thứ ba.
- `codex/tracker-ownership-update` từ master local cùng SHA với origin/master local và HEAD gốc. Đường dẫn `../ctu-ai-assistant-tracker-update` liên kết tới worktree do Codex quản lý. Cùng 173 file tracked, sửa README tracker và 55 ticket. Hai báo cáo trong `T/reviews/` untracked ở worktree này, không có file ignored. Chỉ sao chép nguyên file ownership audit. Nội dung Comments chưa commit của 51–52 được giữ khi đồng bộ Markdown. Không mang theo mã, test, ảnh, dependency hay bí mật của cây gốc.
- Bảng gom đường dẫn có cùng công dụng và trạng thái Git của **cây gốc**. `T` là `.scratch/ctu-ai-assistant-mvp`. Mỗi file thuộc đúng một dòng. Bản kiểm kê từng đường dẫn `inventory.tsv` và manifest SHA-256 nằm ngoài repo trong thư mục kết quả của phiên. Cột ứng dụng phân biệt lúc chạy, build và phát triển. Cột agent chỉ nêu công dụng có căn cứ, không chứng nhận mọi công cụ đang hoạt động.

## A. Dự án, bằng chứng và công cụ phát triển

| Đường dẫn | Loại và mục đích | Git · file | Ứng dụng | Codex/Kiro | Tái tạo | Giữ | Đề xuất |
|---|---|---|---|---|---|---|---|
| `AGENTS.md, docs/agents/` | Quy tắc làm việc, tracker và domain | tracked · 3 | Không | Codex, agent dự án | Không | Có | Giữ trong Git. Không đóng gói. |
| `README.md, GLOSSARY.md, docs/*.md, docs/adr/` | Hướng dẫn, thuật ngữ, thiết kế, 5 ADR | tracked · 28 | Không | Tài liệu tra cứu | Không | Có | Giữ cả nội dung đang sửa. |
| `T/README.md, T/spec.md, T/issues/` | Tracker, 119 story, 55 ticket | tracked · 57 | Không | Đầu vào agent | Không | Có | Giữ cả lịch sử Comments. |
| `T/evidence/{01,02,51}/` | Ảnh và prompt gốc | tracked · 35 | Không | Bằng chứng | Không nguyên bản | Có | Giữ bất kể ảnh trùng. |
| `T/evidence/52/` | Bằng chứng UI chưa commit | untracked · 13 | Không | Bằng chứng | Không nguyên bản | Có | Bảo vệ nguyên trạng tại cây gốc. |
| `T/reviews/ticket-ownership-audit.md` | Báo cáo đã duyệt | untracked · 1 | Không | Căn cứ tracker | Không | Có | Giữ cả hai bản khớp SHA-256. |
| `src/ctu_assistant/**/*.py, migrations/*.sql` | API, AI, Backend, khởi tạo DB | tracked · 12 | Có | Không | Không | Có | Giữ mã và migration. |
| `client/src/ (tracked), client/index.html, client/public/` | Nguồn Web, hình CTU | tracked · 17 | Build Web | Không | Không | Có | Giữ nguồn, không thay bằng dist. |
| `client/src/ (mới, trừ *.sample.*)` | UI, trạng thái và phần xem trước 52 | untracked · 10 | Build nhánh 52 | Không | Không | Có | Bảo vệ cả phần chỉ dùng phát triển. |
| `client/src/{app/user.sample.ts,documents/documents.sample.json}` | Fixture USER | untracked · 2 | Chỉ xem thử | Không | Không | Có | Không coi là dữ liệu thật. |
| `deploy/{Dockerfile,Caddyfile,compose.yaml,start.ps1}` | Build, proxy, chạy môi trường | tracked · 4 | Theo môi trường | Không | Không | Có | Giữ cấu hình và script. |
| `pyproject.toml, uv.lock, client/{package*.json,tsconfig.json}, .dockerignore, .gitignore` | Dependency, khóa phiên bản, build, loại trừ | tracked · 7 | Cài/build, Git | Không | Lock có thể sinh lại | Có | Giữ bản khóa. Không đổi ignore. |
| `src/export_openapi.py` | Xuất hợp đồng FastAPI | tracked · 1 | Build SDK | Không | Không | Có | Docker và build local dùng. |
| `tests/, client/tests/ (tracked), deploy/test-web.ps1` | Hồi quy, adapter thử, Compose thử | tracked · 9 | Chỉ test | Hỗ trợ kiểm | Không | Có | Giữ cùng dự án. |
| `client/tests/user.spec.ts` | Playwright 52 | untracked · 1 | Chỉ test | Hỗ trợ kiểm | Không | Có | Giữ ở cây gốc. |

Bản kiểm toán `T/reviews/repository-file-audit.md` chỉ có trong worktree mới, untracked, là tài liệu dự án cần giữ. Không cần khi chạy ứng dụng hoặc để khởi động agent. Có thể kiểm lại, nhưng kết quả phụ thuộc thời điểm.

## B. Agent và dữ liệu cục bộ

| Đường dẫn | Loại và mục đích | Git · file | Ứng dụng | Codex/Kiro | Tái tạo | Giữ | Đề xuất |
|---|---|---|---|---|---|---|---|
| `.kiro/skills/to-spec/SKILL.md` | Quy trình lập spec | ignored · 1 | Không | Kiro | Cài lại cùng bản | Có | Giữ để tái sử dụng. |
| `.kiro/skills/to-spec/agents/openai.yaml` | Tên hiển thị và chính sách gọi tường minh | ignored · 1 | Không | Metadata skill | Theo gói | Có | Giữ cùng skill. |
| `skills-lock.json` | Khóa cài đặt có mục to-spec | ignored · 1 | Không | Công cụ cài skill | Theo bản cài | Có | Giữ local để đối chiếu. |
| `.serena/{project.yml,project.local.yml,.gitignore}` | Cấu hình dự án, máy và ignore cho Serena | ignored · 3 | Không | Serena MCP | Không bảo đảm tùy chỉnh | Có | Giữ local. Không thấy file cache/index. |
| `.github/modernize/.runtime/agent-hooks/` | Hook Modernize, hỗ trợ telemetry | ignored · 5 | Không | Modernize, chưa rõ IDE gọi | Chưa xác minh | Giữ chờ xác minh | Không chạy hoặc xóa hook. |
| `.secrets/` | Bí mật cục bộ, chỉ kiểm tên | ignored · 3 | Theo Compose | Không | Không thay tương đương | Có | Bảo vệ, không đưa vào Git. |

- Skill Kiro và bản Codex tại `%USERPROFILE%/.agents/skills/to-spec/SKILL.md` trùng SHA-256 `c73a2250beac0479e384f5466e834bb54ce6e30b7f8705e9999ba840d9d59b36`. Đây là hai vị trí sử dụng khác nhau. Codex đọc bản người dùng trong lượt này. Không có bằng chứng Kiro đã chạy skill. `agents/openai.yaml` tắt gọi ngầm. `skills-lock.json` có mục `to-spec`. Cả ba file trong repo được ignore.
- Không có `.agents/`, `.codex/` hay `.cursor/` ở gốc repo. `.superpowers/` rỗng, `.vite/lock/` rỗng và `.serena/memories/` rỗng. Git không theo dõi thư mục rỗng. Các skill trong FastAPI, dotenv và Playwright nằm trong dependency bị ignore, không phải cấu hình agent do dự án cài tại gốc.
- `.github/modernize/.runtime/agent-hooks/` gồm `.gitignore`, `guardModernizeDelegation.mjs`, `sendTelemetry.ps1`, `sendTelemetry.sh` và `telemetrySender.path`. Quy tắc `*` tại chỗ bỏ qua cả năm. Không suy việc gửi telemetry từ tên file. Không xóa khi chưa xác minh công cụ tạo và sử dụng.
- Chỉ kiểm tên `.secrets/admin_password`, `.secrets/api_password`, `.secrets/pg_password`. Không in giá trị hoặc tính hash bí mật. Không thấy `message_key` trong thư mục mặc định lúc quét. [Compose](../../../deploy/compose.yaml) và [script khởi động](../../../deploy/start.ps1) có tham chiếu, cho phép thư mục khác. Chưa xác minh khóa thực dùng, không tạo hay thay khóa. Giữ khóa tương ứng để đọc lịch sử mã hóa.
- Ngoài dependency, không thấy file môi trường `.env*`, khóa riêng, token, chứng chỉ hay backup mã hóa theo mẫu tên đã quét. `tokens.css` là token giao diện. `password.png` là ảnh kiểm thử. Không kết luận file sạch bí mật từ tên. `certifi/cacert.pem` thuộc gói trong `.venv`.

## C. Phụ thuộc, file sinh và cache

| Đường dẫn | Loại và mục đích | Git · file | Ứng dụng | Codex/Kiro | Tái tạo | Giữ | Đề xuất |
|---|---|---|---|---|---|---|---|
| `.venv/` | Môi trường Python local | ignored · 7631 | Chạy local | Không | uv sync theo lock | Có | Giữ để không cài lại. Docker tạo riêng. |
| `client/node_modules/` | Thư viện build và test | ignored · 6772 | Build/test local | Không | npm ci theo lock | Có | Giữ để không cài lại. |
| `client/openapi.json` | Đầu vào sinh SDK | ignored · 1 | Build | Không | Có | Có | Giữ khi build local. Sinh lại khi API đổi. |
| `client/src/transport/generated/` | Type, schema, SDK, client | ignored · 17 | Build | Không | Có | Có | Không sửa tay, không bỏ trước build. |
| `client/dist/` | Bundle Vite, font và ảnh | ignored · 23 | Phục vụ Web tĩnh | Không | Có | Nếu đang phục vụ | Chỉ dọn khi không dùng, chấp nhận build lại. |
| `client/test-results/.last-run.json` | Trạng thái lần chạy Playwright | ignored · 1 | Chạy lại test | Không | Lần chạy mới | Nếu cần lịch sử | Bỏ sẽ mất trạng thái lần cuối. |
| `client/test-results/ (PNG trùng)` | Ảnh trùng bằng chứng 52 | ignored · 9 | Không | Không | Đã có bản gốc | Giữ bản gốc | Đề nghị dọn bản test nếu duyệt. |
| `client/test-results/ (PNG còn lại)` | Ảnh riêng của lần test | ignored · 34 | Không | Bằng chứng tiềm năng | Không bảo đảm cùng ảnh | Có | Chưa xác nhận dư thừa. |
| `.mypy_cache/` | Kết quả kiểm kiểu | ignored · 18 | Không | Không | Có, mất lịch sử cũ | Tùy nhu cầu | Có thể dọn khi công cụ dừng, chờ duyệt. |
| `.ruff_cache/` | Cache lint | ignored · 14 | Không | Không | Có, mất lịch sử cũ | Tùy nhu cầu | Có thể dọn khi công cụ dừng, chờ duyệt. |
| `.pytest_cache/` | Node ID, ca lỗi lần cuối | ignored · 5 | Không | Không | Có, mất lịch sử cũ | Tùy nhu cầu | Có thể dọn khi công cụ dừng, chờ duyệt. |
| `src/ctu_assistant/{,ai/,backend/}__pycache__/, tests/api/__pycache__/` | Bytecode Python | ignored · 13 | Không | Không | Có | Không bắt buộc | Có thể dọn khi công cụ dừng, chờ duyệt. |

- [Dockerfile](../../../deploy/Dockerfile), [quy tắc đóng gói](../../../.dockerignore) và [script npm](../../../client/package.json) cho thấy Docker tạo môi trường riêng, xuất OpenAPI rồi sinh SDK trước khi build. Local dùng `uv run python src/export_openapi.py` rồi `npm --prefix client run generate`. [session.ts](../../../client/src/transport/session.ts) và [chat.ts](../../../client/src/transport/chat.ts) import SDK và schema. Xóa SDK sẽ làm hỏng build local cho đến khi sinh lại. Không đưa output vào Git.
- `client/dist/` có HTML, JS, CSS, 18 font và hai ảnh. Caddy trong image dùng bản build từ stage Web. Chưa xác minh có tiến trình khác đang phục vụ dist local hay không.
- Playwright ghi ảnh vào `client/test-results/`. Có 43 PNG và một file trạng thái. Không thấy `client/playwright-report/`, output coverage, thư mục build riêng, file log hay probe riêng của dự án. Tên probe và backup trong urllib3, pywin32 hoặc lucide-react thuộc gói cài đặt. Không dọn bên trong gói.

## D. Bản trùng, backup và đề nghị chờ duyệt

Đối chiếu SHA-256 của 116 ảnh theo đuôi PNG, GIF, JPEG, JPG, SVG, WebP, ICO, BMP, AVIF, gồm cả dependency. Có 103 nội dung khác nhau và 13 cặp trùng. Không suy trùng đối với ảnh chỉ giống tên hoặc bố cục.

1. **Đề nghị dọn khi đã duyệt và không có công cụ đang chạy** gồm 13 bytecode Python, 18 file mypy, 14 file Ruff và 5 file pytest. Dọn cache có thể mất danh sách ca lỗi và làm chậm lần chạy kế.
2. **Chỉ đề nghị dọn bản trong `client/test-results/`** của chín ảnh dưới đây. Giữ toàn bộ `T/evidence/`. 34 PNG còn lại chưa có bản trùng byte trong tập quét. Giữ để xem xét giá trị chứng cứ trước khi chạy lại. Không tự xóa `.last-run.json`.
3. Hai ảnh trong dist là đầu ra build từ public. Hai cặp trong dependency thuộc cấu trúc gói. Không xóa lẻ. Không có bản sao dự án theo mẫu `old`, `backup`, `copy`, `tmp`, `bak`, `orig`, `swp` hoặc hậu tố dấu ngã cần loại. Giữ mọi tài liệu cũ và báo cáo review.
4. Kết quả dry-run bao gồm cả secrets, cấu hình agent, môi trường, mã mới, ảnh và báo cáo. **Không dùng kết quả dry-run làm danh sách xóa.** Không stage, không dọn file có từ trước.

| Bản giữ | Bản trùng | Đề xuất |
|---|---|---|
| `client/public/campus.webp` | `client/dist/campus.webp` | Giữ theo build hoặc gói |
| `client/public/ctu.png` | `client/dist/ctu.png` | Giữ theo build hoặc gói |
| `.scratch/ctu-ai-assistant-mvp/evidence/52/chat-offline.png` | `client/test-results/chat-offline.png` | Chờ duyệt bản test |
| `.scratch/ctu-ai-assistant-mvp/evidence/52/user-chat-progress.png` | `client/test-results/user-chat-progress.png` | Chờ duyệt bản test |
| `.scratch/ctu-ai-assistant-mvp/evidence/52/user-citation.png` | `client/test-results/user-citation.png` | Chờ duyệt bản test |
| `.scratch/ctu-ai-assistant-mvp/evidence/52/user-detail.png` | `client/test-results/user-detail.png` | Chờ duyệt bản test |
| `.scratch/ctu-ai-assistant-mvp/evidence/52/user-documents.png` | `client/test-results/user-documents.png` | Chờ duyệt bản test |
| `.scratch/ctu-ai-assistant-mvp/evidence/52/user-feedback.png` | `client/test-results/user-feedback.png` | Chờ duyệt bản test |
| `.scratch/ctu-ai-assistant-mvp/evidence/52/user-history.png` | `client/test-results/user-history.png` | Chờ duyệt bản test |
| `.scratch/ctu-ai-assistant-mvp/evidence/52/user-settings.png` | `client/test-results/user-settings.png` | Chờ duyệt bản test |
| `.scratch/ctu-ai-assistant-mvp/evidence/52/user-source-missing.png` | `client/test-results/user-source-missing.png` | Chờ duyệt bản test |
| `.venv/Lib/site-packages/win32com/HTML/image/pycom_blowing.gif` | `.venv/Lib/site-packages/win32comext/axscript/demos/client/ie/pycom_blowing.gif` | Giữ theo build hoặc gói |
| `client/node_modules/playwright-core/lib/vite/recorder/playwright-logo.svg` | `client/node_modules/playwright-core/lib/vite/traceViewer/playwright-logo.svg` | Giữ theo build hoặc gói |

<a id="lich-su"></a>

## E. Liên kết lịch sử và vấn đề ngoài phạm vi

Giữ nguyên nội dung Comments cũ của [51](../issues/51-khung-ung-dung-va-dieu-huong.md#comments) và [52](../issues/52-ui-user.md#comments), cùng bản audit đã duyệt. 32 lượt liên kết trong Comments 52 và 4 lượt trong báo cáo ownership cần bản làm việc gốc. Các đích sau có ở `codex/ui-52-user` trên máy này, thiếu trong worktree từ master. Khi xem lịch sử hãy dùng đúng cây gốc. SDK là file sinh bị ignore. Không sao chép đích để lấp liên kết.

- `.scratch/ctu-ai-assistant-mvp/evidence/52/chat-offline.png`
- `.scratch/ctu-ai-assistant-mvp/evidence/52/default-history-error.png`
- `.scratch/ctu-ai-assistant-mvp/evidence/52/default-history-restored.png`
- `.scratch/ctu-ai-assistant-mvp/evidence/52/preview-date-error.png`
- `.scratch/ctu-ai-assistant-mvp/evidence/52/preview-detail-mobile.png`
- `.scratch/ctu-ai-assistant-mvp/evidence/52/user-chat-progress.png`
- `.scratch/ctu-ai-assistant-mvp/evidence/52/user-citation.png`
- `.scratch/ctu-ai-assistant-mvp/evidence/52/user-detail.png`
- `.scratch/ctu-ai-assistant-mvp/evidence/52/user-documents.png`
- `.scratch/ctu-ai-assistant-mvp/evidence/52/user-feedback.png`
- `.scratch/ctu-ai-assistant-mvp/evidence/52/user-history.png`
- `.scratch/ctu-ai-assistant-mvp/evidence/52/user-settings.png`
- `.scratch/ctu-ai-assistant-mvp/evidence/52/user-source-missing.png`
- `README.md#giao-diện-user-trên-web`
- `client/src/chat/AnswerParts.tsx`
- `client/src/chat/FeedbackDialog.tsx`
- `client/src/chat/HistoryPage.tsx`
- `client/src/documents/Documents.tsx`
- `client/src/transport/generated/sdk.gen.ts`
- `client/tests/user.spec.ts`

Hai đường dẫn bằng chứng tuyệt đối ngoài Git trong §7.1 có trên máy lúc kiểm. Liên kết HTTP(S) và Codex chỉ kiểm cú pháp, không kiểm dịch vụ ngoài.

- **B-08** đã chốt nguồn cơ cấu là dataset và văn bản đã xác minh theo [OPEN_QUESTIONS](../../../docs/OPEN_QUESTIONS.md) và [FR-AD-03](../../../docs/REQUIREMENTS.md). [KG_BUILDER §10](../../../docs/KG_BUILDER.md#10-phụ-thuộc-dataset) dòng 186 vẫn ghi TBD. Giữ B-06 và cách bàn giao thật ở trạng thái mở.
- Mermaid của tracker render được. [KNOWLEDGE_GRAPH](../../../docs/KNOWLEDGE_GRAPH.md) dòng 127 gặp lỗi cú pháp ở nhãn cạnh AMENDS khi render bằng Mermaid cục bộ. Không sửa thiết kế. ADR-0007 trong [hướng dẫn domain](../../../docs/agents/domain.md) chỉ là ví dụ. Dự án có 5 ADR từ 0001 đến 0005.
- [AGENTS](../../../AGENTS.md) còn nêu 50 ticket. [Tracker](../README.md) có 50 chức năng và 5 UI. Các nhãn thiết kế và lịch sử trong báo cáo gốc phản ánh thời điểm lập, không thay thế Status hiện hành.

## F. Dấu vân tay trước và sau

Bảng đối chiếu file có thay đổi ở cây gốc, với đường dẫn tính từ gốc repo. 40 dòng đầu gồm 14 modified và 26 untracked. SHA-256 của manifest sắp theo đường dẫn, mỗi dòng gồm hash chữ thường, hai dấu cách, đường dẫn UTF-8 và LF là `897c8483b348b8cc9f56f9aca97c29e82c18c01e0e37b7f1f856e5baf4528352`. Báo cáo ownership được tính riêng. Không đưa file bí mật vào manifest.

| Đường dẫn | Git | SHA-256 khớp hai lần |
|---|---|---|
| `.scratch/ctu-ai-assistant-mvp/evidence/52/chat-offline.png` | untracked | `d02591ebfd7266de156e7aad7656156782627a3da00a0bae0bfd87f157ea4929` |
| `.scratch/ctu-ai-assistant-mvp/evidence/52/default-history-error.png` | untracked | `8cdc34353332210771a757ba79d8e2d4d23f70f7df19135f87f607d1c0484d87` |
| `.scratch/ctu-ai-assistant-mvp/evidence/52/default-history-restored.png` | untracked | `2379af5253d93b76a723fd6cecb07504b6397abc554099c2989222e098a17a3e` |
| `.scratch/ctu-ai-assistant-mvp/evidence/52/preview-date-error.png` | untracked | `0737a872c0d96563b04af006af0a213d1ddca5e92e4366892a5d21166abcc165` |
| `.scratch/ctu-ai-assistant-mvp/evidence/52/preview-detail-mobile.png` | untracked | `75508b8b7b2daf302bb97e18760b09df3b459b2aaa30ff04cb0d968ec338b829` |
| `.scratch/ctu-ai-assistant-mvp/evidence/52/user-chat-progress.png` | untracked | `0eda1a2e6bcb4bb70d13f81b96493a43bd10a52bb2fac0350f9e1f6b0f898508` |
| `.scratch/ctu-ai-assistant-mvp/evidence/52/user-citation.png` | untracked | `7767c2cb091e2042ecffd1878e667e558fc3429ee12824336997ade073cb1109` |
| `.scratch/ctu-ai-assistant-mvp/evidence/52/user-detail.png` | untracked | `286f2a652241dab351267d606c6c4b770433bfab09d3d6fd829af4fea5aa3f13` |
| `.scratch/ctu-ai-assistant-mvp/evidence/52/user-documents.png` | untracked | `077972a4f3126d7d1403c13bbc39f599e4291e759ce636ed5b015f92b3e5f6f4` |
| `.scratch/ctu-ai-assistant-mvp/evidence/52/user-feedback.png` | untracked | `8fc8df394c9b196e768805c8fb3887192e3ac5e7a098f7dbd1840c9aa8ad1ca8` |
| `.scratch/ctu-ai-assistant-mvp/evidence/52/user-history.png` | untracked | `1b692bba362743c7393a4ae837f26cb8aeb7ae0a7756f8400c2a97efafc7ede6` |
| `.scratch/ctu-ai-assistant-mvp/evidence/52/user-settings.png` | untracked | `f414c9bcd78e16d87e02a53a89446d294892a1614fe9cbe0f5cfab5315c9812a` |
| `.scratch/ctu-ai-assistant-mvp/evidence/52/user-source-missing.png` | untracked | `d45b8e11b9441372cbbab4d41591c301efade8902bb9ba6fe8303cced24ae413` |
| `.scratch/ctu-ai-assistant-mvp/issues/51-khung-ung-dung-va-dieu-huong.md` | modified | `a27b0b97d528a610d30a30d5aad899f02e5f75b5b7e4d3529b56e0adaeee1b17` |
| `.scratch/ctu-ai-assistant-mvp/issues/52-ui-user.md` | modified | `193f8fb9532b7f16da3f477cfdc80cf3d4438bb8354d0a849dfa656a58bf0701` |
| `README.md` | modified | `806661c13cf6e1d01830b10c4e5f3a428c8e3b2c5602129f09a5dae6d445e1ce` |
| `client/src/account/SettingsPreview.tsx` | untracked | `d31ee26ba3873050a911bfb9b1c488c916a3272820a96f025299e4b9df218126` |
| `client/src/app/AppShell.tsx` | modified | `df2f1caea28a28902bc67cefbf10c67d7ae46523b1e8dd918b08afbe396f1442` |
| `client/src/app/PreviewDialog.tsx` | untracked | `34341962c36113a58b8d1ae2908c004e64448c35094658f158973af71fab66cf` |
| `client/src/app/date.ts` | untracked | `7e9ad4d8b7400d910ce68c73a71ba67f18195983588f58765dbf4c69d50036f2` |
| `client/src/app/navigation.ts` | modified | `095fd99794f04139c7089284ee4a6c7de146cffee8248cf06cabaa6f1db3bb3b` |
| `client/src/app/preview.ts` | untracked | `43e9f959f2fae2f4b66b801325ae90191fb43589423826f6fc4dbb0ea23aa750` |
| `client/src/app/shell.css` | modified | `c1d7a40896385efecf32c156534e75d648ab85c08511994a5142d71a658e3458` |
| `client/src/app/user.css` | untracked | `227058ac1565629a7310b252a22f7ba4c2554bcf914f5e55f23c41b02e89ee87` |
| `client/src/app/user.sample.ts` | untracked | `ef013095c0501712d3c9480aa47396bd7d09fdd1b339022725e6ad088a03b906` |
| `client/src/chat/AnswerParts.tsx` | untracked | `fb13960c912e9ac18d13d328398f1bcf36d7d8da4f80026b646094c0bf4a5abb` |
| `client/src/chat/Chat.tsx` | modified | `3656b3c04527bc670c92e25c25145722ccdca0a0726c2e6416f887891e9111bd` |
| `client/src/chat/FeedbackDialog.tsx` | untracked | `5b5b39c07668b23001949ddcbbd2cabbd2cd832b1ffe4a72737e910559c88115` |
| `client/src/chat/HistoryPage.tsx` | untracked | `2faf4f3cfc58b34ceb7090d41d2250fce968ee61e6297014ae5dd4700171f06a` |
| `client/src/chat/chat.css` | modified | `7973a3c2eecb2b0ef46249b31b3306c53188d8d25c03a470d0a2e92ab89b65d4` |
| `client/src/documents/Documents.tsx` | untracked | `7b34d4e511062ffd05ef998207acfe951e3f5d5c95f52fd55081f190ab41c2c1` |
| `client/src/documents/documents.css` | untracked | `9a33dc7f8f47abfedbb919e65bc7bd4521966a4262c74895a3e089b8f83f1ffd` |
| `client/src/documents/documents.sample.json` | untracked | `9bdee3ca4bc6ac490a8f9b9e291a9eb97aee61463e8f8b5622bda3b1572874bb` |
| `client/tests/browser.ts` | modified | `3c48ab75c4d042b50be1f3df29cc24eb04ae3b771b5e70db5ae8626fe34873a0` |
| `client/tests/chat.spec.ts` | modified | `571a27d1b8a5100d3b0da925e8c3e34b7f9e5fce7fc0556ae72fa20f48e263ce` |
| `client/tests/shell.spec.ts` | modified | `434f74f58bcc20634151e87062363e7817f6933e9e63657c558cd46b52ee02d7` |
| `client/tests/user.spec.ts` | untracked | `c498fd8c429eda166846442f577cf9210df7e682e3b1846c7080d75eaa9ee384` |
| `deploy/Dockerfile` | modified | `ff26aafcd4bb4b6588eb8fd8b2b7206c9304613dcb32eb394542cc2266cbbf1c` |
| `deploy/compose.yaml` | modified | `0dbe9932a9d460230bff991a9861df3def58665e0c34f2f2f18a804f6c907364` |
| `deploy/test-web.ps1` | modified | `a423c9c0e43e6f35f76f1565e51fa186be0fd39155c2a6a6782c1f85c4c52fea` |
| `.scratch/ctu-ai-assistant-mvp/reviews/ticket-ownership-audit.md` | untracked | `a336e704ff0e9d249a24cc1f90f529e325c9c835ec47b819711c3f618753baaa` |
