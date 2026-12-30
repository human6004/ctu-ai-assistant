# 05: Phát hiện thay đổi làm hỏng lượt hỏi ngay trong CI

Status: done

Blocked by: 02

Giai đoạn: P1

User story: 3, 4, 119

**Mục tiêu.** Tác giả nhận phản hồi khi thay đổi làm hỏng đăng nhập, stream, hợp đồng client hoặc ranh giới ứng dụng, không cần GPU hay dịch vụ bên ngoài để suy luận.

**Phạm vi.** J-04, ADR-0004. GitHub Actions trên push và pull request. Kiểm lát đã có, tự thu nhận ca mới khi từng module xuất hiện. Không dựng trước module rỗng, không CD.

**Chủ trì và giao diện.** Quy trình CI dùng OpenAPI của FastAPI, bản build Web và image ứng dụng. Dùng công cụ sẵn có theo TECH_STACK §8, kiểm tra import theo CODEBASE_DESIGN §2 (Import Linter PROPOSED).

**Seam kiểm thử.** Seam 1. Chạy pytest cho đăng nhập và lượt hỏi qua HTTP/SSE. Từ P2 thêm seam 2 và 3 khi có. Lint, kiểm kiểu, import, dependency và build là kiểm tra bổ trợ.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | — |
| Backend/Domain Owner | 05 quy trình CI, không thêm API |
| Integration Owner | 05 nối OpenAPI, client, kiểm phụ thuộc và build |
| Acceptance Owner | 05 · S1, thử phá hợp đồng. Bổ sung S2/S3 khi có |
| Dữ liệu và điều kiện kiểm | **Thử** · CI và build thật, kho tạm. Không gọi cloud. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [02](02-hoi-dap-dau-tien.md).
- Ticket phụ thuộc trực tiếp gồm [47](47-kiem-tra-quyen-va-an-toan.md).

## Tiêu chí nghiệm thu

- [x] Ca hợp lệ tạo được client khớp OpenAPI, vượt `ruff`, `mypy`, ESLint, pytest và `docker build` cho các image hiện có. Không đẩy image. Chạy `pip-audit`, `npm audit`, cấu hình Dependabot.
- [x] Thử thay đổi làm sai hợp đồng hoặc phụ thuộc ngược và chứng minh kiểm tra phát hiện. Cấm vòng import, backend gọi nội bộ AI/Neo4j/Builder, AI gọi backend, worker nạp API, gói dùng chung import ngược.
- [x] CI thường dùng PostgreSQL và Neo4j thật qua testcontainers theo nhu cầu, File Storage tạm và adapter giả sau các port. Không dùng thông tin kết nối phục vụ người dùng, tải LLM lớn hoặc gọi Cloud API. Hủy môi trường kể cả khi test lỗi.
- [x] Không đóng gói fixture, adapter giả, snapshot thử hoặc secret vào image chạy thật. Kiểm model thật chạy riêng khi cần, không thêm benchmark vào CI.

## Comments

- Bắt đầu trên `codex/05-ci-luot-hoi` tại `origin/master` = `54f7ada` (PR #10). 02 đã done, UI First đã đóng. 03 và dataset thật không chặn 05.
- Tác giả duyệt ba job song song `quality`, `integration`, `audit`. Playwright hồi quy local riêng. Giữ J-04, ADR-0004 và nhãn quyết định gốc.
- [Ma trận nghiệm thu, baseline, thử lỗi và review](../evidence/05/results.md).

### Kết quả local

1. Ruff, mypy 16 tệp, ESLint, OpenAPI → SDK → TypeScript và Vite đạt. Pytest 103/103, Node 19/19, build api và proxy đạt. Hai audit báo 0 lỗ hổng đã biết. Workflow và Dependabot qua kiểm schema, actionlint đạt.
2. Đổi operation ID bị chặn tại client với TS2339. Import AI nội bộ và vòng identity ↔ conversations đều làm test lỗi. Đã sửa kiểm gói cha và bổ sung hồi quy sau review.
3. Đã kiểm đăng nhập, HTTP và SSE với PostgreSQL testcontainers và ChatModelPort giả. Ép pytest lỗi, không còn container thử, mạng hay volume mới. Chưa cần Neo4j hoặc File Storage ở P1.
4. Hai image mặc định qua kiểm. Bản chứa mật khẩu giả và bản bật preview đều bị chặn. Quét theo dấu hiệu, có giới hạn ghi trong báo cáo. Không chạy model thật hay benchmark.

Baseline Playwright 181/183. Kiểm lại preview 183/183 trên Compose mới, production 7/7 và 9/9. Không sửa nghiệp vụ, test hay assertion cũ. Hai reviewer đã kiểm lại sau sửa.

### Nghiệm thu GitHub Actions · 4/4

[PR #11](https://github.com/human6004/ctu-ai-assistant/pull/11), commit `4c7e6541130341da7dab9c4222ce5663a6e59327`. Cả [push](https://github.com/human6004/ctu-ai-assistant/actions/runs/50951488372) và [pull_request](https://github.com/human6004/ctu-ai-assistant/actions/runs/50951873844) đều đạt ba job `quality`, `integration`, `audit`. Mỗi run đạt 103/103 pytest, 19/19 Node, build và kiểm hai image api, proxy. pip-audit và npm audit không báo lỗ hổng đã biết. Kết hợp các phép thử lỗi local ở trên, đủ bốn tiêu chí của 05.

Cấu hình Dependabot đã qua kiểm schema. Hoạt động cập nhật phiên bản trên nhánh mặc định cần xác minh sau merge.
