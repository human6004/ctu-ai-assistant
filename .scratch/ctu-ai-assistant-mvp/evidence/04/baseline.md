# Trước triển khai Ticket 04

Mã nguồn và kiểm thử tại `aedc71eb0e3fbf003012407d8aa52d0c6f9b9d34` (PR #9). Đây là mốc so sánh, không dùng để đánh dấu tiêu chí 04.

- Node 24.15.0, `node --test client/tests/mobile.unit.ts client/tests/navigation.unit.ts client/tests/sessionViews.test.ts` đạt 19/19.
- Python 3.12.10, `uv run --frozen pytest -q` đạt 54/54 trong 83,47 giây. PostgreSQL 17.11 và Caddy trong testcontainers.
- `uv lock --check`, Ruff check, Ruff format --check, mypy (14 tệp), xuất OpenAPI, sinh SDK, TypeScript và Vite đạt. Hai cảnh báo MODULE_LEVEL_DIRECTIVE từ lucide-react.
- `npm --prefix client audit` báo ba mục moderate cùng nguồn GHSA-rfgr-cjwv-66j6, semver 7.8.4 qua @hey-api/shared và @hey-api/openapi-ts. `audit --omit=dev` báo 0.
- Compose production cô lập ở 9443, VITE_UI_PREVIEW=0, 120/IP và 60/tài khoản mỗi 60 giây. Chromium chạy `shell.spec.ts` đạt 5/5. Đã gỡ stack thử.
- Compose preview trên master, `deploy/test-web.ps1` đạt 155/156 trong 6,7 phút. `admin.spec.ts:481` trượt tại kiểm tra lưu lượng sau ca, thiếu POST /api/v1/me/terms. Chạy lại riêng ba lần trên stack mới đạt 2/3, lỗi giống lần đầu. Chưa xác định nguyên nhân.
