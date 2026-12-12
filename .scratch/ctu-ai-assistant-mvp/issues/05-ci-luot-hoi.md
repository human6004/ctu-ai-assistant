# 05: Phát hiện thay đổi làm hỏng lượt hỏi ngay trong CI

Status: ready-for-agent

Blocked by: 02

Giai đoạn: P1

User story: 3, 4, 119

**Mục tiêu.** Tác giả nhận phản hồi khi thay đổi làm hỏng đăng nhập, stream, hợp đồng client hoặc ranh giới ứng dụng, không cần GPU hay dịch vụ bên ngoài để suy luận.

**Phạm vi.** J-04, ADR-0004. GitHub Actions trên push và pull request. Kiểm lát đã có, tự thu nhận ca mới khi từng module xuất hiện. Không dựng trước module rỗng, không CD.

**Chủ trì và giao diện.** Quy trình CI dùng OpenAPI của FastAPI, bản build Web và image ứng dụng. Dùng công cụ sẵn có theo TECH_STACK §8, kiểm tra import theo CODEBASE_DESIGN §2 (Import Linter PROPOSED).

**Seam kiểm thử.** Seam 1. Chạy pytest cho đăng nhập và lượt hỏi qua HTTP/SSE. Từ P2 thêm seam 2 và 3 khi có. Lint, kiểm kiểu, import, dependency và build là kiểm tra bổ trợ.

## Tiêu chí nghiệm thu

- [ ] Ca hợp lệ tạo được client khớp OpenAPI, vượt `ruff`, `mypy`, ESLint, pytest và `docker build` cho các image hiện có. Không đẩy image. Chạy `pip-audit`, `npm audit`, cấu hình Dependabot.
- [ ] Thử thay đổi làm sai hợp đồng hoặc phụ thuộc ngược và chứng minh kiểm tra phát hiện. Cấm vòng import, backend gọi nội bộ AI/Neo4j/Builder, AI gọi backend, worker nạp API, gói dùng chung import ngược.
- [ ] CI thường dùng PostgreSQL và Neo4j thật qua testcontainers theo nhu cầu, File Storage tạm và adapter giả sau các port. Không dùng thông tin kết nối phục vụ người dùng, tải LLM lớn hoặc gọi Cloud API. Hủy môi trường kể cả khi test lỗi.
- [ ] Không đóng gói fixture, adapter giả, snapshot thử hoặc secret vào image chạy thật. Kiểm model thật chạy riêng khi cần, không thêm benchmark vào CI.

## Comments
