# Ticket 24 · Bộ nhớ dài hạn theo tài khoản

[Ticket](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/24-ghi-nho-va-xoa-giua-hoi-thoai.md) · [REST và SSE](../../../../tests/api/test_long_term_memory.py) · [API](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/docs/API_DESIGN.md#bộ-nhớ-dài-hạn-ticket-24) · [Bộ nhớ](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/docs/MEMORY.md#6-long-term-memory)

Nhánh `feat/24-long-term-memory` tách từ `master` và `origin/master` tại `c31023f`. Kiểm trên PostgreSQL thật, hai Graph Release thử cô lập, nhiều tài khoản và adapter giả. Test trình duyệt dùng Chromium chạy nền với Web và API qua HTTPS trong Compose riêng.

## Nghiệm thu

| AC | Hành vi đã kiểm |
|---|---|
| 1 | Lượt hoàn tất lưu tối đa một mục cho mỗi khóa `role`, `unit`, `presentation`, `topic`. REST trả ID, nguồn hội thoại, tin nhắn và mốc cập nhật. Kiểm thay thế theo tin nguồn, bỏ đơn vị trùng hồ sơ, quay lại đơn vị hồ sơ và giá trị mã hóa trong Store. |
| 2 | Loại sai schema, sai loại, giá trị không có trong nguồn, nhãn hợp lệ kèm dữ liệu cấm, chỉ thị và kết luận pháp lý. Kiểm cả khi adapter cắt mất nhãn mật khẩu, email hoặc địa chỉ. Kiểm dương với số văn bản, chủ đề “Chứng cứ điện tử”, đơn vị viết tắt, sở thích ở câu riêng. Đọc lại sau khi tác vụ nền kết thúc. |
| 3 | Hội thoại mới dùng giả định về người hỏi trước khi hỏi lại, nêu nguồn giả định khi ảnh hưởng mức phụ cấp. Kiểm sửa nghề, hợp đồng, hỏi hộ và trả lời làm rõ cho người khác. Kiểm đầu vào sinh, căn cứ, Verifier và vết run. Adapter thiếu `is_local=True` không được nhận bộ nhớ hoặc gọi trích xuất. |
| 4 | Thiếu phiên nhận 401, xóa ID của chủ khác nhận 404. Chặn phiên hết hạn lúc đợi khóa. Xóa một mục giữ mục khác. Xóa tất cả giữ lịch sử và tài khoản khác. Kiểm resume sau xóa và sau khi có thông tin mới. Giữ kết quả trích xuất đến sau 204, đóng và mở lại client để kiểm mục đã xóa không trở lại. |
| 5 | Nhật ký ngoài dump chỉ có chủ, phạm vi, khóa và mốc PostgreSQL. Thiếu tệp khi xóa trả 503 và giữ dữ liệu. Thử nạp lại bản cũ của Store cô lập và gọi `replay_deletions` nhiều lần sau xóa một mục hoặc tất cả. Giữ mục cùng khóa tạo sau mốc xóa. |

## Trình duyệt

[Máy tính](user-settings.png) · [Màn hình 390 px](mobile-account-390.png) · [Tài khoản và Lịch sử](../../../../client/tests/user.spec.ts#L1594) · [Chọn và xóa](../../../../client/tests/user.spec.ts#L1642) · [Cảm ứng](../../../../client/tests/mobile.spec.ts#L806)

- Tái hiện lỗi gốc tại `user.spec.ts:1629` trên `c31023f`. Sau khi mở Lịch sử, danh sách thực tế có `GET /api/v1/conversations`. Khi đã tích hợp, mở Tài khoản, sang Lịch sử và quay lại chỉ cho phép lần lượt GET bộ nhớ, GET danh sách hội thoại, GET bộ nhớ.
- Kiểm danh sách trống, chọn mục, chọn tất cả, hủy, xác nhận, tải lại và kiểm lịch sử còn nguyên. Trước xác nhận không có yêu cầu ghi. Sau xác nhận chỉ có DELETE đúng ID hoặc toàn bộ và GET đồng bộ. Kiểm riêng [Tra cứu qua Tài khoản](../../../../client/tests/user.spec.ts#L197) và hai lần F5 thiếu khóa. Chỉ cho phép làm mới phiên, đọc hồ sơ và thử lại khóa phiên.

## Kiểm thử và giới hạn

- TDD tại ba giao diện đã thống nhất. Đã tái hiện lỗi qua REST/SSE, thao tác phục hồi và Playwright trước khi sửa. Kiểm tra trình duyệt lần đầu sau tích hợp phát hiện thêm một kỳ vọng danh sách rỗng khi đi từ Tra cứu qua Tài khoản. Sau khi đối chiếu request và sửa bài kiểm, hai lượt chạy toàn bộ qua `deploy/test-web.ps1` đều đạt 239/239 (14,1 và 12,2 phút). Kiểm lại bốn luồng liên quan đạt 4/4. Các chỉnh sửa sau khi khởi chạy lượt Web cuối chỉ liên quan đến lọc ứng viên ở Backend và kiểm thử Python.
- Ngày 29/12/2026, chạy `uv run --frozen pytest -v --tb=short` một lượt trên mã cuối của Ticket 24, nền `c31023f` đã gồm PR #43 (`af924b6`). Python 3.12.10 và pytest 9.2.0 trên Windows. Kết quả `636 passed in 1509.82s (0:25:09)`, mã thoát 0. Cả 636 mã ca khớp danh sách thu thập, không bỏ qua ca nào. Trong đó có 36 ca bộ nhớ dài hạn, 32 ca hỏi nối tiếp, 12 ca làm rõ và 13 ca lịch sử.
- Lỗi trùng cổng Docker 51640 ở lượt hồi quy trước không tái diễn. Lượt kiểm cuối dùng một tiến trình pytest cho toàn bộ bộ kiểm thử. CI chia pytest thành ba nhóm theo PR #43.
- Ruff, định dạng và mypy đạt trên 64 tệp. Đã sinh OpenAPI và SDK, chạy ESLint, TypeScript, Vite và Node (21/21). Vite cảnh báo bỏ qua chỉ thị `use client` của thư viện khi đóng gói.
- Bộ lọc dựa trên schema, nguồn và mẫu tiếng Việt. Chưa đo khả năng nhận diện văn bản tự do của Local LLM hay độ bao phủ trên dữ liệu thật. Trích xuất chạy nền sau khi lưu kết quả. Nếu tiến trình dừng đột ngột, lượt đang trích xuất có thể chưa tạo mục mới.
- Chỉ thử áp dụng dấu xóa trên Store phục hồi cô lập. Chưa diễn tập cả quy trình sao lưu và khôi phục, chưa thử APK native. Giữ nguyên trạng thái PROPOSED cho phương án J-03. Chưa thực hiện Ticket 25.

## Standards

Rà độc lập toàn bộ thay đổi từ `c31023f` và các tệp mới, sau đó rà tập trung từng phần sửa qua bản chụp worktree. Mức cao nhất đã xử lý là P1. Không còn phát hiện mở. Các sửa chính gồm loại mảnh dữ liệu nhạy cảm trong [bộ lọc](../../../../src/ctu_assistant/ai/long_term.py), chờ hết tác vụ nền trước khi kiểm kết quả âm, kiểm lại phiên sau khi lấy khóa và giải phóng lượt hỏi trước khi trích xuất. Lần rà cuối chỉ xét thay đổi ngăn lưu ngày họp làm đơn vị và ca hồi quy.

## Spec

Rà riêng theo năm AC và hành vi Cài đặt. Mức cao nhất đã xử lý là P1. Không còn phát hiện mở. Đã sửa xử lý hỏi hộ qua làm rõ, vai trò hợp đồng, quay lại đơn vị hồ sơ, giữ dấu xóa qua lần khởi tạo tiếp theo và phân biệt số nhà với lịch họp. Đã kiểm lại yêu cầu đọc khi mở Tài khoản, quay lại từ Lịch sử và hủy xóa trên màn hình cảm ứng. Lần rà cuối trên mỗi trục là rà tĩnh phần sửa. Kết quả chạy kiểm thử ghi riêng ở trên.
