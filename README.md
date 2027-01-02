# CTU AI Assistant

Trợ lý tra cứu quy định và quy trình nghiệp vụ cho cán bộ, giảng viên Trường Đại học Cần Thơ. Trọng tâm phát triển là một Agent biết tìm thêm căn cứ, hỏi lại khi thiếu dữ kiện và dẫn người đọc đến đúng đoạn nguồn. Thầy cô được phân công có thể sửa và duyệt tri thức ngay trong ứng dụng. Quyết định chính thức thuộc về đơn vị có thẩm quyền.

**Chạy với AI thật trên laptop** theo [hướng dẫn cấu hình và phát hành](docs/OPERATIONS.md#model-và-kho-tri-thức). Chế độ `-AI` nối các endpoint OpenAI-compatible, KG Builder, kho tệp và hai đích Neo4j. Đã thử trên hai điều của Bộ luật Lao động. Khi dùng API ngoài để thử, chỉ cho phép bản phát hành và câu hỏi công khai đã chọn trong [cấu hình model](docs/OPERATIONS.md#đổi-model-hoặc-nơi-chạy). Phạm vi này chưa bao phủ quy định nội bộ CTU. Cài mặc định bên dưới chỉ chạy Web, API và PostgreSQL.

Có thể dùng [Colab T4 và XGrammar qua terminal](docs/OPERATIONS.md#colab-và-gpu-riêng) để thử Agent trên dữ liệu công khai. Web vẫn dùng cấu hình LLM riêng.

## Hiện dùng được gì?

| Thành phần | Đã có | Giới hạn |
| --- | --- | --- |
| USER | Hỏi tiếp, dừng, mở nguồn, tìm, đổi tên, xuất và xóa hội thoại. Báo sai chia sẻ đúng lượt đã chọn và căn cứ. | Xóa hội thoại xóa cả checkpoint, phản hồi và mục nhớ liên quan. Lịch sử chưa tự xóa theo thời hạn. |
| LEGAL_OFFICER | Có quyền cá nhân, xử lý phản hồi về nội dung và căn cứ, duyệt tài liệu và chuẩn bị bản cập nhật. | Chỉ trên Web máy tính. ADMIN áp dụng hoặc khôi phục. |
| ADMIN | Thêm tổng quan, [cấu hình AI](docs/OPERATIONS.md#đổi-model-hoặc-nơi-chạy), mọi loại phản hồi, tài khoản và nhật ký. | Chỉ trên Web máy tính. Không được đọc lịch sử riêng của tài khoản khác. |
| Tri thức và AI | Agent chọn công cụ, kiểm hiệu lực và trích dẫn. Web mở lại đoạn đã duyệt sau khi tải lại. | Mở vùng trang cho PDF, ảnh và bản đọc Word nhập từ Web, mở bản trích cho nguồn nhập thủ công. Câu nhiều ý có thể chỉ trả phần đã kiểm. |
| Quản lý tri thức | Web chạy với `-AI` có **Quản trị → Quản lý tri thức** trên máy tính để [lọc theo đơn vị quản lý hoặc phạm vi áp dụng, theo dõi nguồn, phiên bản và ảnh hưởng](docs/KNOWLEDGE_GRAPH.md#đơn-vị-và-hồ-sơ), [nhập lô PDF, DOCX, ảnh, Markdown kèm nguồn hoặc bản trích JSON](docs/KNOWLEDGE_GRAPH.md#từ-tệp-gốc-đến-nội-dung-đã-duyệt), đối chiếu, xác nhận sửa đổi, duyệt từng tài liệu và phát hành theo đợt. Có thể xem lược đồ, mở từng nút và đối chiếu đồ thị dự phòng trước khi áp dụng. ADMIN áp dụng cập nhật và khôi phục. Điện thoại chỉ phục vụ hỏi đáp, xem lại hội thoại, nguồn và thiết lập cá nhân. | Cần kiểm chữ, bảng và phạm vi sửa đổi. Word hiển thị theo đoạn và hàng. Không tự ghép các sửa đổi phức tạp. |
| Android | Android và Web điện thoại chỉ cấp phiên USER. APK dùng chung giao diện React, cùng tài khoản và lịch sử trên máy chủ. | Đã thử trên giả lập. [Nhận diện trình duyệt](docs/OPERATIONS.md#phiên-quyền-và-dữ-liệu-riêng) có giới hạn. |

## Chạy Web trên Windows

Cài Docker Desktop, bật Linux containers qua WSL 2 và đợi Docker sẵn sàng. Mở PowerShell ở gốc repo. Nếu đã chạy dự án từ worktree khác, [kiểm tra tên project và thư mục bí mật](docs/OPERATIONS.md#khởi-động-và-nâng-cấp) trước khi dùng chung volume. Lệnh sau dựng Web, khởi tạo PostgreSQL và ADMIN, rồi mở API qua Caddy.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\deploy\start.ps1
```

Để chạy đầy đủ với Ollama cục bộ, worker, OCR và hai Neo4j, dùng `pwsh -File .\deploy\start.ps1 -Ollama`. Xem [thiết lập model và quyền gửi dữ liệu lần đầu](docs/OPERATIONS.md#khởi-động-và-nâng-cấp). Thêm `-Android` để mở APK đã cài trên giả lập, thêm `-NoBuild` khi dùng lại image đã dựng. Các lần chạy dùng chung project `ctu-ai-assistant`.

1. Mở địa chỉ script in ra, mặc định [https://localhost:8443](https://localhost:8443), bằng đúng tên `localhost`. Caddy dùng chứng chỉ nội bộ. Nếu trình duyệt cảnh báo, [kiểm tra CA của môi trường](docs/OPERATIONS.md#khởi-động-và-nâng-cấp).
2. Lần đầu, đăng nhập bằng `admin@example.org` và mật khẩu ngẫu nhiên trong `.secrets/admin_password`. Có thể đặt `$env:ADMIN_EMAIL` trước lần cài đầu. Đồng ý xử lý dữ liệu, đổi mật khẩu trong **Tài khoản** rồi đăng nhập lại.
3. Vào **Hỏi đáp**, gõ câu hỏi và nhấn Enter. Dùng Shift + Enter để xuống dòng. Thử ba câu dưới đây trên bản cài mới.

| Câu hỏi | Phản hồi dự kiến |
| --- | --- |
| Trợ lý làm được gì? | `ANSWERED` với lời giới thiệu theo mẫu |
| Tôi được nghỉ phép bao nhiêu ngày? | `UNAVAILABLE` vì chưa có bản tri thức đang phục vụ |
| Hôm nay thời tiết thế nào? | `ABSTAINED` vì ngoài phạm vi |

Chọn **Dừng** để hủy lượt. Đóng tab vẫn để máy chủ xử lý. Nếu mất phản hồi, chọn **Tải lại hội thoại** để kiểm tra bản lưu trước khi gửi lại. Trong **Lịch sử**, tìm theo tiêu đề, đổi tên, xóa hoặc tải JSON từng hội thoại. Chọn **Tải thêm hội thoại** hoặc **Tải tin nhắn cũ hơn** khi cần xem các trang trước. **Tài khoản** cho phép xuất toàn bộ lịch sử. Tệp xuất chứa nội dung riêng tư ở dạng đọc được.

ADMIN vào **Quản trị** để cấp tài khoản `USER` hoặc `LEGAL_OFFICER` và mở **Nhật ký hoạt động** để tra thao tác. Chuyển sang giao diện USER vẫn giữ quyền API của tài khoản hiện tại.

Để dừng mọi dịch vụ, kể cả AI, dùng lệnh sau với project mặc định. Giữ nguyên volume. Khi chạy lại, dùng cùng thư mục `.secrets/` và cùng project Compose. Script không đặt lại mật khẩu ADMIN đã đổi.

```powershell
docker compose -p ctu-ai-assistant -f deploy/compose.yaml -f deploy/ai.yaml stop
```

## Phát triển

- [Kiến trúc](docs/ARCHITECTURE.md) mô tả FastAPI, React, TypeScript, Capacitor, PostgreSQL và ranh giới giữa API với worker.
- [Knowledge Graph](docs/KNOWLEDGE_GRAPH.md) giải thích nguồn chuẩn, OCR, phiên bản, Neo4j và phát hành an toàn.
- [AI Agent](docs/AI_AGENT.md) trình bày cách tìm căn cứ, làm rõ, kiểm chứng và dùng ngữ cảnh.
- [Vận hành](docs/OPERATIONS.md) có cấu hình, bảo mật, sao lưu, bản xem trước, lệnh kiểm thử và cách dựng APK.
- [Lộ trình](ROADMAP.md) theo dõi năm cụm chức năng. [Quy ước làm việc](AGENTS.md) áp dụng cho các thay đổi trong repo.

Các [biên bản và ảnh kiểm thử](.scratch/ctu-ai-assistant-mvp/evidence/) ghi kết quả tại thời điểm thử. Các số hiệu cũ trong đó chỉ dùng để tra lịch sử. Có thể xem [lần kiểm giao diện tổng hợp](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/reviews/ui-first-final-acceptance.md) hoặc dùng `git show 556ae97:README.md` để xem danh mục cũ.

Giao diện dùng [logo](https://www.ctu.edu.vn/images/branding/logo/CTU_logo.png) và [màu nhận diện CTU](https://www.ctu.edu.vn/branding), phông Be Vietnam Pro đóng gói cùng ứng dụng và [bộ biến CSS dùng chung](client/src/app/tokens.css).
