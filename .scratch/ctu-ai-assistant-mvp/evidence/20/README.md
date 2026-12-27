# Ticket 20 · Tra đơn vị phụ trách và hướng dẫn liên hệ

Nhánh `feat/20-contact-guidance` từ `master` tại `bf00f790dd47dcc6e76c5f0f64ea4b2be0d1eb53`. Kiểm qua Seam 1 và giao diện chat. Toàn bộ tên, số văn bản, địa chỉ và tài khoản trong ví dụ đều là dữ liệu thử.

## Đối chiếu tiêu chí

1. **Đúng thời điểm và đủ đơn vị.** [Fixture D20 và kiểm REST/SSE](../../../../tests/api/test_responsible_unit.py) chạy qua Builder, phê duyệt và kích hoạt release thử. Hỏi cấp bản sao ngày 31/12/2025 trả Phòng Hồ sơ cũ. Ngày 01/01/2026 trả Ban Văn thư (Điều 3) và Phòng Lưu trữ (Điều 2). Hỏi riêng Điều 2 chỉ lấy Phòng Lưu trữ. Không lấy đơn vị tài khoản hoặc đơn vị ngoài bản chiếu làm căn cứ.
2. **Ưu tiên căn cứ.** Khi chưa rõ hạn nhận báo cáo, `PARTIAL` vẫn dẫn bước 1 giao Ban Văn thư. Hỏi bước 2 chưa có nguồn không được dùng chức năng chung để kết luận. [Ca xung đột](../../../../tests/api/test_applicability_conflict.py) giữ hai mức hỗ trợ đang mâu thuẫn và chỉ ra Khoa Kinh tế nhận hồ sơ từ đúng Citation cho cả `ABSTAINED` và `PARTIAL`. Khi cần diễn giải chuyên môn, hai phân công đã kiểm được ưu tiên hơn cấu hình gợi ý. Kiểm thêm Claim chung nhiều điều, sửa đổi chưa xác minh và adapter gợi tên giả dù bộ kiểm ngữ nghĩa trả `SUPPORTED`.
3. **Gợi ý hoặc chưa xác định.** [Ca cấu hình PostgreSQL](../../../../tests/api/test_contact_guidance.py) phân biệt `suggested` với `assigned`. Gợi ý không có Claim giao việc. Không có cấu hình phù hợp, chủ đề mơ hồ hoặc sai release thì trả `unknown`. [Ca tiếp tục sau làm rõ](../../../../tests/api/test_clarification_resume.py) kiểm chủ đề chỉ xuất hiện ở câu trả lời bổ sung.
4. **Liên hệ và lịch sử.** Chỉ giữ trường có giá trị và tham chiếu nguồn. Có ca điện thoại và địa chỉ hợp lệ nhưng email thiếu nguồn, ca chỉ có email, ca chỉ nêu tên. Đổi cấu hình đầu mối sau lượt hỏi không đổi kết quả cũ. Backend lưu hướng dẫn trong nội dung tin nhắn mã hóa, phát cùng giá trị ở `run.completed`. Chat nối `claim_ids` với Citation khi hiển thị.

## Kiểm giao diện

- Chromium riêng chạy bản build Web mặc định qua HTTPS loopback với FastAPI, PostgreSQL 17.11 và Neo4j 5.26 thử. Đăng nhập USER, gửi ba câu hỏi về cấp bản sao, bồi dưỡng và học bổng. Nhận SSE và tải lại sau từng câu, so nội dung hướng dẫn trước và sau F5. Cả ba khớp. Chiều rộng 320 px không tràn ngang. Không ghi nhận `pageerror`.
- Ảnh từ luồng nối trực tiếp gồm [phân công và hai trích dẫn](live-chat.png), [gợi ý](live-suggested.png) và [thiếu đầu mối](live-unknown.png).
- [Playwright](../../../../client/tests/chat.spec.ts) dùng fixture tại biên REST/SSE để kiểm thứ tự trích dẫn đảo, liên hệ dài và nhãn trên [desktop](contact-assigned.png), [320 px](contact-mobile.png), [gợi ý](contact-suggested.png), [chưa xác định](contact-unknown.png).

## Lần tích hợp đầu ngày 27/12/2026

- Pytest toàn bộ tại thời điểm tích hợp đạt **437/437** trong 24 phút 28 giây, gồm kiểm import, image API và proxy. Sau review bổ sung 6 ca. Lần thu thập cuối có **443 ca**.
- Kiểm lại các tệp bị ảnh hưởng đạt **55/55** trong 9 phút 05 giây, gồm 13 ca riêng của Ticket 20 và các ca hồi quy trích dẫn, xung đột, truy xuất, hiệu lực, phạm vi áp dụng. Bộ làm rõ và tiếp tục đạt **12/12** trong 3 phút 11 giây. Các nhóm có ca trùng với lần chạy toàn bộ.
- Playwright Compose đạt **229/229** trong 13,9 phút, gồm ba ca Ticket 20. Node đạt **21/21**. Phiên Chromium nối trực tiếp với API thử đạt `LIVE20_OK`.
- Ruff, kiểm định dạng và mypy đạt trên 59 tệp Python. Sinh OpenAPI/SDK, ESLint, TypeScript, build Web, kiểm lockfile, pip-audit và npm audit đều đạt. Không thay dependency.
- Review độc lập đã chỉ ra năm trường hợp cần sửa. Đã tái hiện và kiểm lại tên bịa không dùng từ khóa, bước không có phân công, điều khoản sửa đổi chưa xác minh, chủ đề bổ sung khi làm rõ và Claim dẫn nhiều điều. Các ca dùng cơ sở dữ liệu tạm, không ghi thông tin đăng nhập vào bằng chứng.

## Kiểm lại sau review độc lập

Ngày 27/12/2026, đối chiếu toàn bộ thay đổi với `bf00f79`, gồm tệp chưa theo dõi. Các vòng sau tập trung phần sửa và luồng gọi liên quan.

- **Standards.** Đã kiểm lại biên Builder, Graph, AI và Backend. Trace giữ kênh phân công lúc hỏi làm rõ. Lỗi đọc nguồn bắt buộc trả `UNAVAILABLE`. Không phát nội dung chưa kiểm qua SSE.
- **Spec Compliance.** S1 tái hiện lỗi trước khi sửa và xác minh lại qua API, SSE và lịch sử. Các ca bao gồm hỏi riêng theo điều, hai đơn vị có Citation riêng, sai chủ đề dù cùng số bước, xung đột về tiền và phân công có điều kiện. Kiểm tên bịa kể cả khi trùng chữ trong số văn bản và kiểm câu tóm tắt hợp lệ sau khi đổi trật tự từ.
- **Kết quả cuối.** Pytest **475/475** trong 21 phút 20 giây, gồm hồi quy Ticket 15–19, kiểm import và image. Playwright **229/229** trong 10,2 phút. Bốn ảnh kiểm giao diện ở trên khớp với lần chạy này. Node **21/21**. Kiểm lockfile, Ruff, mypy, ESLint, OpenAPI, SDK, TypeScript, build Web, pip-audit và npm audit đều đạt.

## Cách kiểm lại

Từ gốc worktree, chuẩn bị Docker, Python, Node và Chromium theo README. Chạy từng lệnh riêng.

```powershell
uv run --locked pytest -q tests/api/test_responsible_unit.py tests/api/test_contact_guidance.py
uv run --locked pytest -q tests/api/test_applicability_conflict.py tests/api/test_clarification_resume.py
uv run --locked pytest -v
uv run --locked ruff check src tests
uv run --locked ruff format --check src tests
uv run --locked mypy src tests
uv run --locked python src/export_openapi.py
npm --prefix client run generate
npm --prefix client run lint
npm --prefix client run build
node --test client/tests/*.unit.ts client/tests/*.test.ts
powershell -NoProfile -ExecutionPolicy Bypass -File .\deploy\test-web.ps1
```

## Phạm vi và giới hạn

- Dùng fixture và adapter giả. Không truy cập dataset thật, không gọi Local LLM hay API model. Không thêm màn ADMIN, không triển khai toàn bộ quy trình hoặc câu hỏi nhiều vế.
- Tra theo cụm chủ đề, điều khoản, mã quy trình hoặc phiên bản đã trích dẫn. Các quy tắc tiếng Việt chưa được đo độ phủ trên câu hỏi tự do. Khi thiếu căn cứ đi kèm hoặc vượt hạn mức ứng viên, không kết luận từ danh sách thiếu.
- Gợi ý theo thời điểm cần bản chiếu đơn vị có ngày hiệu lực. Với bản chiếu cũ thiếu ngày bắt đầu, cần tạo lại và kiểm định bản chiếu trước khi dùng gợi ý. Lần kiểm tra này chỉ dựng release thử.
- Migration 012 giữ cấu hình và liên hệ theo release cho fixture. Kiểm tham chiếu nguồn khác rỗng trên từng trường. Chưa đối chiếu nguồn thực tế. Thiết kế và trạng thái các quyết định trong tài liệu giữ nguyên.
- Thanh tiêu đề có sẵn vẫn hiện “Chưa kết nối nguồn văn bản” tĩnh cả khi release thử đang hoạt động. Phần trả lời bên dưới hiển thị đúng dữ liệu của lượt. Ticket này không đổi trạng thái kết nối toàn ứng dụng.
