# Ticket 22 · Lịch sử và bản xuất hội thoại

Nhánh `feat/22-conversation-history` tách từ `master` và `origin/master` tại `b19120977851c197e3e00b6e99088a7b941ef695` (đã có Ticket 21). [Tiêu chí gốc](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/22-lich-su-va-xuat-hoi-thoai.md) · [Hợp đồng REST](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/docs/API_DESIGN.md#lịch-sử-hội-thoại-ticket-22) · [Kiểm thử S1](../../../../tests/api/test_history.py).

## Kết quả theo tiêu chí

1. **Tìm và đổi tên.** Tìm theo tiêu đề toàn bộ lịch sử của phiên, kể cả tiêu đề từ câu hỏi đầu và mục ngoài trang đầu. Đổi tên, hỏi tiếp, tải lại và đăng nhập lại vẫn giữ tên. PostgreSQL lưu tiêu đề mới bằng cùng cơ chế mã hóa với tin nhắn, ngữ cảnh gắn với chủ, hội thoại và mục đích. Migration 013 không viết lại tin nhắn cũ. Kiểm cursor danh sách khi đổi tên đúng mục cuối trang, cursor tin nhắn khác hội thoại và cặp hỏi đáp bị cắt qua hai trang. Trình duyệt mở lại từ Lịch sử và Tài khoản, xem đủ cặp trong hộp phản hồi.
2. **Giữ nguyên bản cũ.** Dựng và kích hoạt hai Graph Release thử qua Builder trên PostgreSQL 17.11 và hai Neo4j 5.26. Đối chiếu Khoản 2 Điều 5 của văn bản thử với sự kiện `answer.delta`, `citations`, `run.completed` và bản lưu. Sau đổi release, so toàn bộ tin, chỉ cờ `release_changed` của câu trả lời đổi. Nguyên văn, phiên bản, tham chiếu nguồn, ngày xét và thời điểm trả lời giữ nguyên. Ngày dữ liệu hiển thị lấy từ lần kích hoạt đầu trong descriptor. Hỏi thêm ở release mới trên cùng hội thoại, chỉ câu trả lời cũ có cảnh báo. Adapter ghi một lần sinh cho câu chào mới. Mở lại và xuất cả hai phạm vi không tăng số lần sinh, gọi có cấu trúc hay embedding.
3. **Xuất JSON.** Bản một hội thoại khớp dữ liệu đã đọc. Bản toàn bộ gồm 101 hội thoại, có 100 hội thoại trống và một hội thoại 202 tin. So cả 202 tin với hai trang REST. Truy vấn cùng snapshot, giới hạn theo chủ và kiểu dữ liệu công khai. Không lấy checkpoint, luồng SSE, vết run hoặc Long-term Memory. Kiểm phản hồi `no-store` và đọc lại hai tệp tải thật bằng Chromium.
4. **Cách ly.** LEGAL_OFFICER và ADMIN không tìm thấy tiêu đề riêng, không dùng được cursor, mã hội thoại, mã tin hoặc mã run của USER. Xuất toàn bộ chỉ thấy lịch sử của người gọi. Đối chiếu dấu nhận biết trong tên và câu hỏi với log `ctu.requests` và thông tin run. Hồi quy HTTPS kiểm thêm nội dung câu hỏi và câu trả lời trong log container, bản mã và vết run. Khi chặn đọc ở PostgreSQL rồi đăng xuất, cả danh sách, tìm kiếm, tin nhắn và bản xuất trả 401. Trình duyệt bỏ phản hồi xuất muộn sau đổi tài khoản.

## Bằng chứng trình duyệt

[Đổi tên](history-rename.png) · [Xuất từng mục và toàn bộ](history-download.png). Ảnh chụp trên Compose thử, khung “Dữ liệu mẫu” tách riêng. [Kiểm thử Lịch sử](../../../../client/tests/user.spec.ts) ép `limit=1` qua API thật và kiểm tệp JSON sau tải. [Kiểm trình bày release](../../../../client/tests/chat.spec.ts) thay phản hồi REST bằng fixture đúng kiểu `Message` để kiểm mốc giờ Việt Nam và cảnh báo. Chuyển release thật trên dữ liệu thử được kiểm riêng ở S1.

## Kiểm tra sau review

Python qua 27/27 ca API chọn lọc và 1/1 kiểm tra ranh giới import. Ruff, định dạng và mypy đạt trên 6 file Python liên quan. Các lệnh pytest dưới đây chạy riêng tại gốc repo.

```powershell
uv run --frozen pytest -q tests/api/test_history.py tests/api/test_conversations.py -k "test_history or conversations_belong or ownership_and_consent or trace_includes or latest_turns or reconcile_records or restart_interrupts or upgrade_002 or failed_run_is_reconciled"
uv run --frozen pytest -q tests/api/test_clarification_resume.py -k "foreign_reads or ac1_ac3_clarify"
uv run --frozen pytest -q tests/ci/test_imports.py -k test_application_imports
```

- Đã tái hiện việc lặp trang khi đổi tên, trả dữ liệu sau khi đăng xuất giữa lúc chờ DB và xuất sai trạng thái sau lỗi ghi. Cursor nay giữ mốc sắp xếp lúc trả trang. API kiểm lại phiên ngoài snapshot và đối soát run trước khi xuất. Cảnh báo dùng từ “phiên bản khác” để đúng cả khi rollback.
- [Ca làm rõ](../../../../tests/api/test_clarification_resume.py) kiểm tài khoản khác không chờ khóa của run quá hạn. Tài khoản chủ xuất trước khi đọc lại vẫn thấy `expired`, nội dung trùng lịch sử. [Ca lỗi kép](../../../../tests/api/test_conversations.py) buộc cả thao tác ghi câu trả lời và đánh dấu thất bại cùng lỗi. Khi DB hoạt động trở lại, xuất ngay trả `failed`.
- Playwright qua 43/43 ca chọn lọc ở `user.spec.ts`, `chat.spec.ts` và `mobile.spec.ts`. Sau khi chỉnh lời giải thích trong khung mẫu và căn lề, kiểm lại 8 ca Ticket 22 cùng 2 ca xem trước, qua 10/10. Đã sinh SDK từ OpenAPI, kiểm TypeScript, ESLint và build Web.

## Review độc lập trước PR

Mốc gốc `b191209` trên `master`. Đối chiếu bốn AC gốc với [phân công 22](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/reviews/ticket-ownership-audit.md#map-15), [thiết kế client](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/docs/CODEBASE_DESIGN.md), [ADR-0005](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/docs/adr/0005-release-hai-instance-neo4j.md) và [ADR-0007](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/docs/adr/0007-phien-android.md).

### Standards

- **P1.** Preflight xuất lịch sử từ WebView bị từ chối. Thêm riêng đường dẫn `/me/conversations/export` vào nhóm cá nhân. Kiểm OPTIONS và GET qua HTTPS cho cả ba vai trò, một hội thoại và toàn bộ. Giữ kiểm phiên, chủ sở hữu và chặn tuyến quản trị.
- **P2.** Chạy ca cách ly trước ca cursor và xuất toàn bộ gây hai lỗi vì tài khoản thử đã có hội thoại. Hai ca đã tính cả danh sách có sẵn. Chạy đảo thứ tự từ 2 lỗi thành 4/4 đạt.
- Hai góp ý về mã lặp đã xử lý trong phần thay đổi. Dùng chung ngữ cảnh mã hóa tiêu đề và lấy giới hạn ô nhập từ schema OpenAPI.

### Spec Compliance

- **AC1, đổi tên.** Chặn PATCH trước khi đến máy chủ, rời rồi trở lại Lịch sử. Trước sửa có thể gửi lần hai vượt lần đầu. Nay giữ trạng thái đang lưu ở controller cùng phiên, kiểm tên sau khi lưu tiếp và F5.
- **AC1, mở lại.** Khi danh sách ban đầu trống, mở Lịch sử qua Tài khoản từng bỏ sót hội thoại vừa tạo ở tab khác. Đã thêm kiểm thử hai tab cùng phiên, mở qua cả Tài khoản và menu, kiểm cả tên mới mà không cần F5.
- **AC2–4.** Đối chiếu bản lưu, trích dẫn và xuất JSON ở S1. Feedback chỉ kiểm đúng cặp cho phần xem trước. Gửi phản hồi thuộc Ticket 28.

Kiểm cục bộ chọn lọc qua 27 ca API ban đầu, 8 ca Android, 4 ca đảo thứ tự, 13 ca `test_history.py` sau khi dùng chung ngữ cảnh mã hóa và 1 ca ranh giới import. Các lượt có ca trùng. Ruff, định dạng và mypy qua 6 tệp Python. ESLint qua 8 tệp TypeScript và TypeScript kiểm kiểu đạt.

Hai lượt rà toàn bộ và hai lượt rà tập trung sau sửa Web, mỗi lượt có hai reviewer độc lập. Lượt cuối không còn lỗi chặn ở cả hai hướng. Đã tái hiện và sửa các trường hợp mở lại lúc PATCH hoặc SSE đang chờ và khi GET lần trước chưa về. Hỏi đáp chờ đổi tên xong mới khởi tạo hoặc khôi phục. Lịch sử hủy lượt đọc cũ khi mở lại, đọc bù sau khi gửi hoặc đổi tên. Ca PATCH đi qua Tài khoản và Hỏi đáp rồi về Lịch sử trước khi nhả yêu cầu.

Playwright đạt 36/36 ca chọn lọc trước các chỉnh sửa cuối và 34/34 ca liên quan trên bản cuối. Dùng cấu hình của `deploy/test-web.ps1` và giới hạn lệnh chạy như sau trong môi trường thử.

```powershell
npm.cmd --prefix client test -- user.spec.ts chat.spec.ts mobile.spec.ts --grep '22 ·|Tìm tiêu đề nhiều|Nhóm 3–5 · Tình huống|[Ll]ịch sử|Back khớp hội thoại|Hội thoại mới không xóa|Đăng nhập lại cùng tài khoản|Back hai lần và Forward'
```

### Kiểm nâng cấp sau CI

[CI push đầu tiên](https://github.com/human6004/ctu-ai-assistant/actions/runs/52138541148) báo 567 ca qua và 1 lỗi so sánh cấu trúc khi nâng từ schema 003. [CI PR cùng SHA](https://github.com/human6004/ctu-ai-assistant/actions/runs/52138550743) ghi nhận cùng lỗi rồi hết hạn 20 phút. Đã tái hiện riêng ca lỗi. Migration 013 thêm cột `title` có giá trị `NULL` cho dòng có sẵn. Bổ sung đúng cột đó vào kỳ vọng, giữ so sánh toàn bộ dữ liệu cũ và kiểm rollback. Không đổi mã chạy, migration hoặc workflow.

`uv run --frozen pytest -q tests/api/test_identity.py -k "upgrade_preserves_003 or reinstall_preserves"` đạt 2/2. Ruff, kiểm định dạng và mypy đạt trên tệp kiểm thử đã sửa.

## Phạm vi và giới hạn

- Tìm tiêu đề đã giải mã trong phạm vi chủ sở hữu. Chi phí tăng theo số hội thoại. Client nối trang trong RAM. Xuất JSON gom dữ liệu trước khi tải, chưa đo giới hạn kích thước ở tải lớn.
- Đã kiểm Chromium và bố cục Mobile trên trình duyệt. Chưa kiểm tải tệp trên APK native hoặc đồng bộ hai kênh của Ticket 39. Xóa thuộc Ticket 25. Không dùng dataset thật, model local, dữ liệu phục vụ hay quy trình đánh giá, huấn luyện. Full regression dành cho CI.
