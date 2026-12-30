# CTU AI Assistant

Trợ lý tra cứu quy định và quy trình nghiệp vụ cho cán bộ, giảng viên Trường Đại học Cần Thơ. Trọng tâm phát triển là một Agent biết tìm thêm căn cứ, hỏi lại khi thiếu dữ kiện và dẫn người đọc đến đúng đoạn nguồn. Thầy cô được phân công sẽ có thể sửa và duyệt tri thức ngay trong ứng dụng. Quyết định chính thức thuộc về đơn vị có thẩm quyền.

**Bản cài mặc định chưa tư vấn trên văn bản thật.** Bạn có thể dùng tài khoản, hội thoại và lịch sử ngay trên Web. Để người dùng hỏi bằng lời của mình và mở đúng nguồn đã duyệt, còn phải nối kho tệp, Neo4j, worker, Local LLM và embedding tự vận hành.

## Hiện dùng được gì?

| Thành phần | Đã có | Giới hạn |
| --- | --- | --- |
| Web và API | Đăng nhập, đồng ý xử lý dữ liệu, hồ sơ, hỏi đáp theo mẫu, xem tiến trình, dừng và nối lại. Có thể tìm, đổi tên và xuất hội thoại. ADMIN quản lý tài khoản và xem nhật ký. | Chưa có chức năng xóa toàn bộ hội thoại cùng checkpoint của các lượt hỏi. |
| Tri thức và AI | Đã thử dựng, duyệt, kích hoạt và quay lại bản cũ trên PostgreSQL và Neo4j. Đã thử tìm nguồn, xét hiệu lực, hỏi lại và kiểm trích dẫn. | Các lần thử dùng văn bản tự tạo và mô hình giả. Thẻ trích dẫn hiển thị đoạn và vị trí từ API, chưa mở được tệp gốc đã duyệt. |
| Quản lý tài liệu | Có màn hình mẫu cho tra cứu, biên tập, xác minh và điều hành bản phát hành. | Bản thường báo “Chưa kết nối nguồn văn bản”. Chưa có luồng tải tệp, OCR và duyệt bản trích trong ứng dụng. |
| Android | Đã thử đăng nhập và hỏi đáp trên giả lập với APK dùng chung giao diện React qua Capacitor. | Chưa kiểm trên máy thật hoặc xác nhận đồng bộ đầy đủ giữa Web và Android. |

## Chạy Web trên Windows

Cài Docker Desktop, bật Linux containers qua WSL 2 và đợi Docker sẵn sàng. Mở PowerShell ở gốc repo. Nếu đã chạy dự án từ worktree khác, [kiểm tra tên project và thư mục bí mật](docs/OPERATIONS.md#khởi-động-và-nâng-cấp) trước khi dùng chung volume. Lệnh sau dựng Web, khởi tạo PostgreSQL và ADMIN, rồi mở API qua Caddy.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\deploy\start.ps1
```

1. Mở [https://localhost:8443](https://localhost:8443) bằng đúng tên `localhost`. Caddy dùng chứng chỉ nội bộ. Nếu trình duyệt cảnh báo, [kiểm tra CA của môi trường](docs/OPERATIONS.md#khởi-động-và-nâng-cấp).
2. Lần đầu, đăng nhập bằng `admin@example.org` và mật khẩu ngẫu nhiên trong `.secrets/admin_password`. Có thể đặt `$env:ADMIN_EMAIL` trước lần cài đầu. Đồng ý xử lý dữ liệu, đổi mật khẩu trong **Tài khoản** rồi đăng nhập lại.
3. Vào **Hỏi đáp**, gõ câu hỏi và nhấn Enter. Dùng Shift + Enter để xuống dòng. Thử ba câu dưới đây trên bản cài mới.

| Câu hỏi | Phản hồi dự kiến |
| --- | --- |
| Trợ lý làm được gì? | `ANSWERED` với lời giới thiệu theo mẫu |
| Tôi được nghỉ phép bao nhiêu ngày? | `UNAVAILABLE` vì chưa có bản tri thức đang phục vụ |
| Hôm nay thời tiết thế nào? | `ABSTAINED` vì ngoài phạm vi |

Chọn **Dừng** để hủy lượt. Đóng tab vẫn để máy chủ xử lý. Nếu mất phản hồi, chọn **Tải lại hội thoại** để kiểm tra bản lưu trước khi gửi lại. Trong **Lịch sử**, tìm theo tiêu đề, đổi tên hoặc tải JSON từng hội thoại. **Tài khoản** cho phép xuất toàn bộ lịch sử. Tệp xuất chứa nội dung riêng tư ở dạng đọc được.

ADMIN vào **Quản trị** để cấp tài khoản `USER` hoặc `LEGAL_OFFICER` và mở **Audit Log** để tra thao tác. Chuyển sang giao diện USER vẫn giữ quyền API của tài khoản hiện tại.

Dừng bằng lệnh sau để giữ các volume. Khi chạy lại, dùng cùng thư mục `.secrets/` và cùng project Compose. Script không đặt lại mật khẩu ADMIN đã đổi.

```powershell
docker compose -f deploy/compose.yaml down
```

## Phát triển

- [Kiến trúc](docs/ARCHITECTURE.md) mô tả FastAPI, React, TypeScript, Capacitor, PostgreSQL và ranh giới giữa API với worker.
- [Knowledge Graph](docs/KNOWLEDGE_GRAPH.md) giải thích nguồn chuẩn, OCR, phiên bản, Neo4j và phát hành an toàn.
- [AI Agent](docs/AI_AGENT.md) trình bày cách tìm căn cứ, làm rõ, kiểm chứng và dùng ngữ cảnh.
- [Vận hành](docs/OPERATIONS.md) có cấu hình, bảo mật, sao lưu, bản xem trước, lệnh kiểm thử và cách dựng APK.
- [Lộ trình](ROADMAP.md) theo dõi năm cụm chức năng. [Quy ước làm việc](AGENTS.md) áp dụng cho các thay đổi trong repo.

Các [biên bản và ảnh kiểm thử](.scratch/ctu-ai-assistant-mvp/evidence/) ghi kết quả tại thời điểm thử. Các số hiệu cũ trong đó chỉ dùng để tra lịch sử. Có thể xem [lần kiểm giao diện tổng hợp](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/reviews/ui-first-final-acceptance.md) hoặc dùng `git show 556ae97:README.md` để xem danh mục cũ.

Giao diện dùng [logo](https://www.ctu.edu.vn/images/branding/logo/CTU_logo.png) và [màu nhận diện CTU](https://www.ctu.edu.vn/branding), phông Be Vietnam Pro đóng gói cùng ứng dụng và [bộ biến CSS dùng chung](client/src/app/tokens.css).
