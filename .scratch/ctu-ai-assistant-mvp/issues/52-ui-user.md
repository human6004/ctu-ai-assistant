# 52: Giao diện USER

Status: done

Blocked by: 51

Giai đoạn: UI First · [Quy ước UI-only](../README.md#ui-only)

User story: 2–5, 29, 32, 41–46, 48, 51, 54, 55, 58, 62, 63, 67–70

**UI Acceptance: PASS · Functional Acceptance: DEFERRED.** 55 đã dùng chung giao diện USER của 52. [Kết quả kiểm lại](#final-52) giữ nguyên phạm vi UI First (6/6 tiêu chí gốc, 8/8 nhóm giao diện, E1–E7 đã xử lý trong giới hạn 01–02 và fixture cô lập). Nghiệm thu tích hợp đầy đủ chờ 04, 22, 28, 29. Kết luận nghiệm thu cũ trong Comments chỉ phản ánh từng lần kiểm.

## Mục tiêu

Người dùng hỏi đáp, mở lại hội thoại, tra cứu văn bản, xem căn cứ và quản lý thông tin cá nhân trong khung [51](51-khung-ung-dung-va-dieu-huong.md).

## Phạm vi

Theo [FUNCTIONAL_DESIGN §5.1, J3 và J5](../../../docs/FUNCTIONAL_DESIGN.md), dùng chung cho cả ba vai trò. Giữ [Chat](../../../client/src/chat/Chat.tsx), [Account](../../../client/src/account/Account.tsx) và `transport` của 01–02. Chỉ dùng fixture riêng cho phần chưa có API. Không gắn trích dẫn mẫu vào câu trả lời thật.

## Thành phần giao diện

- Danh sách hội thoại, tìm trong lịch sử, nội dung chat, tiến trình, ô nhập, thẻ trích dẫn và mẫu phản hồi. Nút dừng chỉ xuất hiện ở trạng thái vô hiệu hóa trên bản mẫu cho tới ticket 04.
- Bộ lọc, danh sách kết quả, chi tiết văn bản và căn cứ. Khung bên cạnh chat vẫn là PROPOSED (story 43).
- Hồ sơ và Cài đặt tài khoản gồm đổi mật khẩu, đăng xuất, thông tin công tác, cách xưng hô, lịch sử và bộ nhớ dài hạn.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 52 giao diện USER và trạng thái Frontend |
| Backend/Domain Owner | 01 và 02 có sẵn |
| Integration Owner | 52 giữ 01–02. Nối mới theo [§4.2](../reviews/ticket-ownership-audit.md#42-user--27-cặp), gồm 04 đến 32 theo từng thao tác |
| Acceptance Owner | 52 · Web + hồi quy S1, 6 tiêu chí và [§7](../reviews/ticket-ownership-audit.md#state) |
| Dữ liệu và điều kiện kiểm | UI · 01–02 và fixture USER, 04 và 29 kiểm tích hợp sau. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [51](51-khung-ung-dung-va-dieu-huong.md).
- Ticket phụ thuộc trực tiếp gồm [55](55-ui-mobile.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [01](01-dang-nhap-web.md), [02](02-hoi-dap-dau-tien.md), [03](03-mo-hinh-local.md), [04](04-noi-lai-va-huy.md), [11](11-tra-truc-tiep-co-trich-dan.md), [14](14-nghiem-thu-p2-tren-tap-that.md), [16](16-tim-bo-sung-bon-kenh.md), [17](17-hieu-luc-va-chuyen-tiep.md), [18](18-doi-tuong-va-xung-dot.md), [19](19-hoi-lam-ro-va-tiep-tuc.md), [20](20-don-vi-phu-trach-va-lien-he.md), [21](21-kiem-chung-toan-bo-cau-tra-loi.md), [22](22-lich-su-va-xuat-hoi-thoai.md), [23](23-hoi-noi-tiep-va-tom-tat.md), [24](24-ghi-nho-va-xoa-giua-hoi-thoai.md), [25](25-xoa-hoi-thoai-va-checkpoint.md), [26](26-cau-hoi-nhieu-ve.md), [27](27-quy-trinh-ho-so-bieu-mau.md), [28](28-phan-hoi-va-tim-lai-can-cu.md), [29](29-cap-va-quan-ly-tai-khoan.md), [30](30-hoi-dap-tren-apk.md), [32](32-tra-cuu-va-mo-nguon.md), [36](36-co-cau-va-dau-moi.md), [39](39-dong-bo-web-android.md), [41](41-phat-hanh-sua-doi-that.md), [47](47-kiem-tra-quyen-va-an-toan.md), [50](50-doi-chieu-nghiep-vu-tren-tap-that.md).

### Thiết kế lại trạng thái Frontend

Tách phiên, mục đang xem và thao tác gửi. Mỗi tab chỉ gửi một lượt tại một thời điểm. Có thể xem A trong khi lượt đã gửi ở B tiếp tục. Kết quả muộn phải khớp phiên, thao tác và đích, không thay nội dung A. 51 quản lý tuyến và tham chiếu an toàn. Mô hình chi tiết ở §7.4 vẫn là đề xuất.

- Back, Forward và F5 với ID đã biết và phiên hợp lệ phải đọc đúng hội thoại kể cả khi tải danh sách lỗi. Phân biệt đang tạo, đã tạo nhưng chưa có câu đầu, đang gửi, chưa xác nhận, đang xử lý, mất kết nối và lỗi đọc. Không suy ID từ tiêu đề hoặc thứ tự. F5 chỉ đọc, không tự POST lại hoặc lưu nháp nhạy cảm để phát lại.
- Giữ đủ năm bộ lọc và văn bản đang xem trong cùng lần đăng nhập qua IndexedDB mã hóa theo phiên. Không để thông tin cá nhân, bộ lọc, ID nghiệp vụ hay khóa ở URL hoặc lịch sử dạng rõ. Khóa giải mã chỉ trong RAM, không lưu rõ trong IndexedDB, localStorage, sessionStorage hay `history.state`. Xác thực lại trước khi nhận khóa sau F5. Khi đổi chủ hoặc phiên, bỏ liên kết và kết quả cũ. Nếu không khôi phục được, báo rõ và cho thử đọc lại an toàn.
- 04 sở hữu chống trùng hai POST, GET đối soát mất 201/202, run, SSE và hủy. 29 quản lý phiên và cấp, thu hồi quyền nhận khóa. UI First chỉ dùng 01–02 cùng fixture cô lập cho phần chưa hỗ trợ. Không cấp khóa thật, thêm API hay nghiệp vụ Backend. Kiểm lại với phiên thật sau cả 04 và 29. 22 cung cấp cặp tin đầy đủ, 28 kiểm quyền gửi. Chưa nghiệm thu tích hợp.

### Phạm vi UI đã duyệt

| Nhóm | Màn hình và tương tác | Tích hợp sau UI |
|---|---|---|
| Chat, chọn hội thoại và điều hướng | Chat mới, đang tạo, đang gửi, chưa xác nhận, đang xử lý, có kết quả, lỗi và mất kết nối. Back, Forward, F5 theo [§7](../reviews/ticket-ownership-audit.md#state). Có ID thì mở đúng bản lưu. Chưa rõ kết quả thì chỉ đề nghị đọc lại. Cho xem hội thoại đã tạo nhưng chưa có câu đầu. Không tự POST lại. | 02 luồng nền. 04 đối soát, dừng và nối lại. 29 cấp lại khóa sau xác thực. |
| Tiến trình và hỏi làm rõ · J1 | Phân biệt chờ xử lý, quá tải, đứt kết nối và bị dừng. Hiện câu hỏi làm rõ, dữ kiện cần, lựa chọn nếu có, ô nhập, đang chờ bổ sung và trường hợp không thể tiếp tục. Giữ riêng câu bổ sung với một câu hỏi mới. Nút dừng thật chờ 04. | 04 vòng đời run. 19 làm rõ, hết hạn và tiếp tục. 23 hỏi nối tiếp. |
| Kết quả và các vế · J2 | Phân biệt ANSWERED, PARTIAL nêu rõ vế còn thiếu, CLARIFY chờ bổ sung, ABSTAINED chưa thể kết luận và UNAVAILABLE khi nguồn hoặc dịch vụ lỗi. Từng vế có căn cứ riêng khi có. Không phát kết luận nháp. Xung đột là lý do kèm nguồn và hướng liên hệ, không tự thêm mã trạng thái API. | 11 thẻ và kết quả trực tiếp. 16 phân biệt lý do. 21 kiểm toàn câu. 26 xử lý nhiều vế. |
| Áp dụng, liên hệ và khuyến cáo | Phân biệt chung và riêng, giả định về đối tượng, hỏi thay, mốc xét, sửa đổi, chuyển tiếp và căn cứ mâu thuẫn. Phân biệt đơn vị được giao, đầu mối gợi ý và chưa xác định. Khi thiếu thông tin thì chỉ nêu tên đơn vị đã biết. Hiện vị trí khuyến cáo F-08 nếu kết luận liên quan quyền lợi, nghĩa vụ hoặc điều kiện hưởng. Câu chữ chính thức TBD. | 17 hiệu lực. 18 áp dụng. 20 liên hệ. 21 gắn khuyến cáo. 36 duy trì đầu mối. |
| Quy trình, hồ sơ và biểu mẫu | Trình bày từng bước, căn cứ, hồ sơ và đơn vị khi có. Nêu rõ danh sách chưa đầy đủ hoặc biểu mẫu chưa xác định nguồn hay hiệu lực. Không tự bổ sung bước, thời hạn hoặc tệp tải. | 27 cung cấp nội dung. 50 đối chiếu CTU thật. |
| Tra cứu và chi tiết căn cứ · J3 | Lọc từ khóa, số hiệu, lĩnh vực, hiệu lực và ngày xét. Phân biệt chưa tải, rỗng, không khớp và lỗi nguồn. Mở từ kết quả hoặc thẻ vào cùng chi tiết, xem nguyên văn, vị trí, phiên bản, cơ quan, ngày, sửa đổi và tệp khi có. Quay lại giữ bộ lọc. Đổi ngày không thay Citation cũ. | 11 cấp Citation. 32 nối tìm, phân trang, chi tiết và tệp. 29 hỗ trợ khôi phục sau F5. |
| Lịch sử, hồ sơ và Cài đặt | Xem danh sách, lọc cục bộ trên phần đã tải, mở lại bản cũ giữ căn cứ gốc và cảnh báo khi release thay đổi. Xem thử đổi tên, xuất một hoặc tất cả, xóa và hủy. Hồ sơ, mật khẩu và đăng xuất theo 01. Mẫu đơn vị, chức danh, cách xưng hô, xem và xóa từng mục hoặc toàn bộ memory. Không thêm bộ chọn vai trò hoặc công tắc ghi nhớ. | 22 lịch sử và xuất. 24 memory. 25 xóa hội thoại. 29 hồ sơ. 39 kiểm hai kênh. |
| Feedback · J5 | Chọn đúng, sai, thiếu căn cứ hoặc góp ý. Ghi chú tùy chọn. Xem trước đúng một lượt và người được xem, đóng là bỏ ghi chú. Thiếu cặp hỏi đáp thì không cho thao tác và nêu lý do. Có mẫu kết quả tìm lại đủ, thiếu căn cứ hoặc lỗi nguồn. Không báo đã gửi khi chỉ xem trước. | 22 lấy đủ cặp. 28 gửi và tìm lại. 37 xử lý trong 53. |

### Hai mức nghiệm thu

**UI Acceptance.** Kiểm từng nhóm trên trình duyệt với fixture cô lập có nhãn, tách hồi quy 01–02. Ghi vai trò, kênh, kích thước, responsive, trạng thái, tương tác, điều hướng, bàn phím, focus và nhãn hỗ trợ. Kiểm mạng và bản build mặc định. Không ghi thật từ mẫu, không báo thành công giả, không xây Backend, API, DB, Builder hoặc chạy model thật cho fixture.

**Functional Acceptance.** Ticket chức năng nối API và cơ sở dữ liệu thật, kiểm quyền, nghiệp vụ, AI/KG khi áp dụng, lỗi, đọc lại và liên thông qua các seam gốc. Ghi bằng chứng riêng theo [quy ước](../README.md#acceptance). UI đạt không đóng phần chức năng.

## Tiêu chí nghiệm thu

- [x] Dùng luồng [02](02-hoi-dap-dau-tien.md) gửi “Trợ lý làm được gì?”, xem tiến trình, đọc câu trả lời, chuyển hội thoại rồi tải lại đúng bản lưu. Khi mất SSE, tải lại lịch sử không gửi lại câu hỏi. Khi nguồn chưa sẵn sàng, giữ cảnh báo và không hiện căn cứ mẫu.
- [x] Lọc cục bộ theo tiêu đề và mở đúng hội thoại của mình trong danh sách đã tải. Trên bản mẫu, xem được lựa chọn đổi tên, xuất, xóa và nội dung chia sẻ khi báo sai. Thông báo nêu rõ chỉ lượt được chọn sẽ tới LEGAL_OFFICER hoặc ADMIN. Không báo đã gửi, dừng, xuất hay xóa khi chưa có API.
- [x] Lọc văn bản mẫu đã phát hành theo từ khóa, số hiệu, lĩnh vực, hiệu lực và ngày xét. Mở kết quả rồi quay lại giữ bộ lọc. Không tạo lượt chat hoặc lộ văn bản đang rà soát.
- [x] Từ kết quả và trích dẫn mẫu, mở đúng điều khoản, phiên bản, nguyên văn, tên, số hiệu, cơ quan, ngày ban hành, hiệu lực tại ngày xét và văn bản sửa đổi. Đổi ngày tra cứu không đổi trích dẫn cũ. Thiếu tệp gốc thì nêu rõ, không tạo liên kết hỏng.
- [x] Hồ sơ hiện đúng tài khoản, đổi mật khẩu và đăng xuất vẫn theo 01. Đơn vị, chức danh và cách xưng hô mẫu có ghi chú chưa thể lưu. Xem danh sách và lựa chọn xóa bộ nhớ mẫu trong Cài đặt. Không có bộ chọn vai trò hay công tắc ghi nhớ.
- [x] Phân biệt đang tải, chưa có lịch sử, không có kết quả và lỗi tải. Có cách quay lại, bỏ lọc hoặc thử lại phù hợp. Lỗi nguồn không được diễn giải thành không có quy định.

## Seam kiểm thử

Trên trình duyệt, hồi quy REST/SSE của 01–02 tại Seam 1 với [các ca chat hiện có](../../../client/tests/chat.spec.ts). Kiểm riêng bản xem trước với hai phiên bản điều khoản, một nguồn thiếu, danh sách rỗng và lỗi tải. Kiểm tra mạng để bảo đảm thao tác mẫu không gọi API chưa có hoặc ghi vào lịch sử thật.

## Ngoài phạm vi

Giữ chat 02, thiết kế lại trạng thái Frontend. Không thêm Backend, tự nối lại hay hủy lượt (04). Trích dẫn và tìm kiếm thật thuộc 11, 32. Quản lý lịch sử, bộ nhớ, phản hồi và lưu hồ sơ mới thuộc 22, 24, 25, 28, 29. Tối ưu riêng cho Mobile thuộc 55.

## Comments

### 12/12/2026 · Kiểm tra giao diện Web

Nhánh `codex/ui-52-user` xuất phát từ `master` và `origin/master` tại `e36e42c`. Ticket 51 đã vào `master` qua PR #2, commit `1e1c03c`. [Hướng dẫn bật bản xem trước](../../../README.md#giao-diện-user-trên-web).

**Hồi quy 01–02 và 51.** Chromium chạy nền với FastAPI, Caddy TLS và PostgreSQL 17 trên Compose thử riêng, cổng 9443. Đã kiểm tra đăng nhập, đồng ý xử lý dữ liệu, đổi mật khẩu, đăng xuất, chuyển tài khoản, vai trò và chế độ USER của ADMIN.

- “Trợ lý làm được gì?” nhận 3 bước [tiến trình SSE](../evidence/52/user-chat-progress.png). Lượt cần nguồn chỉ hiện bước đã nhận và cảnh báo. Không gắn căn cứ mẫu. Có thể xem lại tiến trình trong phiên. Bản lưu hiện ngày xét từ `as_of` qua biểu tượng lịch.
- [Mất SSE](../evidence/52/chat-offline.png) rồi tải lại lịch sử chỉ có một POST tin nhắn. [Lịch sử](../evidence/52/user-history.png) lọc tiêu đề ngay trên danh sách đã tải, mở đúng hội thoại và giữ lựa chọn sau F5. Đã kiểm tra danh sách trống, không khớp, lỗi mạng và thử lại bằng một GET.

**Giao diện xem trước.** Các ca trong [user.spec.ts](../../../client/tests/user.spec.ts) theo dõi yêu cầu mạng khi thao tác. Tra cứu, mở trích dẫn, nhập phản hồi, thử đổi tên, xuất, xóa và chọn bộ nhớ không gọi API hay tạo lượt hỏi.

- [Phản hồi](../evidence/52/user-feedback.png) chỉ hiện lượt đã chọn, ghi chú và thông báo người xem là LEGAL_OFFICER hoặc ADMIN. Đóng hộp thoại bỏ ghi chú. Nút gửi và dừng bị vô hiệu hóa.
- [Tra cứu](../evidence/52/user-documents.png) lọc theo từ khóa, số hiệu, lĩnh vực, tình trạng và ngày xét. Đã thử lỗi 503, tải lại, nguồn chỉ có bản đang rà soát và tìm không có kết quả. Cả nút quay lại và Back của trình duyệt giữ bộ lọc.
- [Trích dẫn mẫu](../evidence/52/user-citation.png) giữ phiên bản 1 ngày 15/03/2025. [Điều 4, khoản 2](../evidence/52/user-detail.png) của 01/QĐ-MẪU chuyển từ 05 sang 03 ngày làm việc vào 01/07/2025. Mở được văn bản sửa đổi và tải tệp văn bản minh họa. [Nguồn thiếu tệp](../evidence/52/user-source-missing.png) có thông báo và không có liên kết tải.
- [Cài đặt](../evidence/52/user-settings.png) tách hồ sơ thật khỏi thông tin công tác, xưng hô và hai mục bộ nhớ mẫu. Đã thử chọn một hoặc tất cả, rời trang và mở lại. Không lưu hay xóa thật.
- Ảnh USER ở 1440×900, ảnh mất SSE ở 1280×720. Kiểm tra thêm Tra cứu, Chi tiết và Tài khoản ở 1024, 820, 390, 320 px với LEGAL_OFFICER và ADMIN trong chế độ USER. Không tràn ngang.

**Rà soát mã**

- **Standards.** Đã xử lý 5 góp ý, gồm kiểm tra ngày không tồn tại trên URL, dùng chung điều kiện bật bản mẫu, đường dẫn trích dẫn, tiêu đề hội thoại và định dạng ngày. Không phát hiện vi phạm quy ước bắt buộc.
- **Spec.** Đã xử lý 3 điểm, gồm hiển thị ngày xét của bản lưu, lọc theo đúng phiên bản và khôi phục mã hội thoại khi quay về từ liên kết trong Tài khoản. Có kiểm thử hồi quy cho cả ba. Thời điểm cập nhật tại client dùng lúc nhận HTTP 202 cho đến khi đọc lại mốc do server lưu.

**Kết quả kiểm thử**

- `powershell -NoProfile -ExecutionPolicy Bypass -File .\deploy\test-web.ps1` đạt **40/40** trong 1,7 phút, gồm 13 ca 01, 9 ca 02, 4 ca 51 và 14 ca 52. Đã dọn môi trường thử.
- `uv run pytest -q` đạt **54/54**. `node --test client/tests/navigation.unit.ts` đạt **5/5**.
- `npm --prefix client run build` đạt typecheck và build. Còn 2 cảnh báo `MODULE_LEVEL_DIRECTIVE` của `lucide-react`. Bản build mặc định không chứa JSON hay nội dung fixture. Đã mở chat, lịch sử, liên kết trích dẫn trực tiếp và tài khoản trên bản này bằng Chromium, không có yêu cầu tải mẫu hay lỗi trang.
- `git diff --check` đạt. Không đổi Backend, DB, transport, phân quyền hay dataset. Kết quả chỉ nghiệm thu giao diện Ticket 52. Nguồn văn bản và các thao tác chưa có API vẫn thuộc những ticket chức năng tương ứng.

### 12/12/2026 · Mở lại sau review độc lập

Kiểm thử trước khi sửa tại Seam 1 bằng Playwright qua proxy, REST và SSE với tài khoản thử riêng. Kiểm lỗi tải lịch sử, Back/Forward và F5 qua giao diện. Kiểm ngày, phiên bản, thông báo, focus và yêu cầu mạng của bản mẫu. Giữ riêng hai phát hiện có từ Ticket 51.

### 12/12/2026 · Sửa sau review trên `codex/ui-52-user` tại `e36e42c`

**Đối chiếu báo cáo và TDD**

Đọc báo cáo `Ticket-52.md` và `test-results.txt` ngày 12/12. Bản trước sửa đạt 40 ca Playwright nhưng còn các lỗi dưới đây. [Bộ kiểm thử USER](../../../client/tests/user.spec.ts) thêm 9 ca và bổ sung assertion cho các luồng cũ. Tái hiện lỗi bằng Chromium trên stack thử qua Caddy TLS, FastAPI và PostgreSQL. Từng nhóm chạy thất bại trước sửa rồi chạy đạt sau sửa.

- **A · Spec 1, P2.** [Chat](../../../client/src/chat/Chat.tsx) và [Lịch sử](../../../client/src/chat/HistoryPage.tsx) tách lỗi đọc danh sách khỏi lỗi tin nhắn. Hai hội thoại có sẵn, GET đầu bị chặn, chọn Hội thoại mới rồi mở Lịch sử. Trước sửa có một thông báo trống sai. Sau sửa hiện [lỗi và nút Thử lại](../evidence/52/default-history-error.png), đúng một GET [khôi phục cả hai hội thoại](../evidence/52/default-history-restored.png). Nếu lần GET sau cũng lỗi, vẫn giữ mục đã có, nội dung đã gửi và bản nháp. Tải danh sách sau khi đứt SSE giữ cảnh báo và nút tải lại tin nhắn. Chỉ một POST câu hỏi.
- **B · Spec 2 và Standards 1–2, P2.** [Tra cứu và Chi tiết](../../../client/src/documents/Documents.tsx) cùng kiểm ngày lịch thực, định dạng bốn chữ số cho năm và phạm vi 0001–9999. Không suy ra hiệu lực hoặc phiên bản khi nhập dở, ngày sai hay năm 10000. Kiểm 29/02 năm 2000, 2024, 2025, 2100, 31/02, 31/04, năm 0000 và sai định dạng. [Backspace vẫn giữ focus](../evidence/52/preview-date-error.png). Mã `effective`, `future`, `expired` tách khỏi nhãn tiếng Việt. Kiểm cả mã và nhãn đã chọn.
- **C · Spec 4, P2.** [Khôi phục hội thoại](../../../client/src/chat/Chat.tsx) theo mục trình duyệt và danh sách chủ hiện tại. Từ B → Lịch sử → A → Back hai lần mở B, Forward mở A. F5, chuyển trong thanh bên và Back qua hội thoại chưa gửi đều khớp ID, nội dung, `aria-current` và route. Back khi POST tạo mới chưa trả về không ghi đè mục trước đó. Đổi USER cùng tab, Back và F5 không thấy tiêu đề, tin nhắn hay yêu cầu đọc ID cũ. Bộ kiểm tra chủ sở hữu Backend giữ nguyên.
- **D · Spec 5, P2.** [Ngày xét trên URL](../../../client/src/documents/Documents.tsx) cập nhật ở mục hiện tại và giữ `from=citation`. 30/06/2025 có phiên bản 1, 05 ngày. Đổi sang 01/07/2025 có phiên bản 2, 03 ngày, đúng sau khi mở văn bản sửa đổi rồi Back và F5. Ngày lọc danh sách được giữ khi quay lại, kể cả danh sách vừa F5 hoặc vừa xem trích dẫn mẫu. Trích dẫn gốc vẫn là 15/03/2025, phiên bản 1. Bốn bộ lọc khác giữ trong phiên tra cứu, không ghi từ khóa vào URL.
- **E · Spec 6, P2.** Tên hỗ trợ của nút phản hồi trùng “Báo sai”. Nút mở lịch sử có cả tiêu đề và thời gian hiển thị. Kiểm Enter mở phản hồi, Escape trả focus, nội dung đúng lượt được chọn.
- **Spec 3 và 7, P3.** Gộp khoảng trắng và xuống dòng trước khi cắt tiêu đề 64 ký tự và khi tìm. Gửi “Nghỉ” rồi xuống dòng, 65 dấu cách, “phép”. Tìm trước và sau F5 đều ra đúng một mục, nội dung gốc giữ nguyên. Lịch sử và Tra cứu thông báo không có kết quả qua `role="status"`. Nhấn Enter ở Bỏ lọc đưa focus về ô tìm.
- **Standards 3–4, P3.** Dùng chung [liên kết mẫu và tên trợ lý](../../../client/src/chat/AnswerParts.tsx), selector biểu tượng 17 px và [đăng nhập, đồng ý](../../../client/tests/browser.ts). Mã thao tác xem trước tách khỏi nhãn. Đăng nhập tài khoản tiếp theo giữ lịch sử trình duyệt.

**Rà soát độc lập sau sửa**

- **Standards** không có vi phạm bắt buộc. Bốn góp ý bảo trì gồm tách lỗi SSE khi tải danh sách, thống nhất ngày tra cứu, tách mã thao tác và dùng chung bước đồng ý. Đã xử lý cả bốn.
- **Spec** phát hiện thêm ba P2 ở tổ hợp mất SSE rồi thử lại danh sách, Back khi POST đang chờ và nút quay lại từ ngày trên URL. Cả ba đã tái hiện và chạy đạt sau sửa. Kiểm thêm đường quay lại từ trích dẫn mẫu.
- Hai điểm có sẵn từ 51 được ghi riêng trong bản làm việc của [Ticket 51](51-khung-ung-dung-va-dieu-huong.md). P2 là UUID còn ở mục lịch sử cũ sau đổi tài khoản. P3 là tên hỗ trợ nút hồ sơ header desktop. Chưa sửa hai điểm này trong 52.

**Nghiệm thu lại 6/6 tiêu chí giao diện**

1. **Đạt** · Luồng REST/SSE 02 gửi câu, nhận tiến trình, cảnh báo khi nguồn chưa sẵn sàng, tải lại đúng bản lưu và xử lý mất SSE. Không gắn căn cứ minh họa vào trả lời thật.
2. **Đạt** · Tìm và mở đúng hội thoại theo chủ. Đổi tên, xuất, xóa và báo sai chỉ xem trước, nói rõ lượt chia sẻ và người nhận. Không xác nhận thành công giả.
3. **Đạt** · Năm bộ lọc trên văn bản mẫu đã phát hành, giữ bộ lọc khi quay lại, không hiển thị bản đang rà soát. Không tạo lượt chat từ tra cứu.
4. **Đạt** · Đúng nguồn, nguyên văn, điều khoản, phiên bản, hiệu lực, văn bản sửa đổi và ngày gốc của trích dẫn. Nguồn thiếu tệp hiện thông báo, không có liên kết tải.
5. **Đạt** · Hồ sơ, đồng ý xử lý dữ liệu, đổi mật khẩu, đăng xuất và khôi phục phiên theo 01. Cài đặt mẫu không lưu thông tin công tác hoặc thay đổi bộ nhớ thật.
6. **Đạt** · Đang tải, chưa có lịch sử, không có kết quả và lỗi tải hiển thị riêng. Có thao tác thử lại, bỏ lọc hoặc quay lại. Không kết luận thiếu quy định khi nguồn lỗi.

**Bằng chứng sau sửa**

- `deploy/test-web.ps1` trên bản sao có SHA-256 khớp 62/62 tệp đầu vào, Compose thử riêng cổng 9443. Chromium đạt **49/49** trong 2,0 phút. Ticket 01 **13/13**, 02 **9/9**, 51 **4/4**, 52 **23/23**. Đã dọn các stack, volume và image thử.
- `uv run --frozen pytest -q --tb=short` đạt **54/54** trong 61,14 giây. `node --test client/tests/navigation.unit.ts` đạt **5/5**. TypeScript `tsc --noEmit`, Vite mặc định và xem trước, Docker proxy mặc định và Compose thử đều đạt. Vite còn hai cảnh báo `MODULE_LEVEL_DIRECTIVE` của `lucide-react`. `npm audit` và `npm audit --omit=dev` đều báo 0 lỗ hổng. `git diff --check` đạt, kiểm riêng 13 tệp mới trong client không có khoảng trắng thừa cuối dòng hoặc dấu xung đột.
- Bản mặc định Vite và Docker đều có 23 tệp, không có JSON mẫu hoặc chuỗi fixture đã kiểm. Chromium dùng tài nguyên Vite mặc định với cùng API thử, không yêu cầu tải mẫu kể cả liên kết trích dẫn trực tiếp. Bản xem trước chỉ tải tài nguyên mẫu tĩnh. Đo riêng khi xem trích dẫn, mở và hủy phản hồi, đổi ngày, mở các lựa chọn đổi tên, xuất và xóa. **0 yêu cầu `/api/`**. Hai lượt SELECT chỉ đọc trên PostgreSQL thử đều đếm **60 hội thoại, 62 lượt hỏi, 124 tin nhắn**.
- Kiểm bàn phím, focus, giảm chuyển động, responsive 320–1440 px và [chi tiết tại 320 px](../evidence/52/preview-detail-mobile.png). Không tràn ngang trong các ca đã đo. Axe-core 4.14.1 và Playwright kiểm 15 trạng thái trên hai bản. Chỉ còn `label-content-name-mismatch` ở `.shell-account` trên desktop thuộc 51. Đã kiểm ngữ nghĩa bằng cây accessibility và live region, chưa nghe trực tiếp bằng trình đọc màn hình.
- Không đổi Backend, API, xác thực, DB, dependency dự án hoặc dataset. Không triển khai 53–55. Kết luận **đủ điều kiện merge trong phạm vi UI-only của Ticket 52** với toàn bộ tệp đã kiểm, gồm cả mã và test chưa được Git theo dõi. Chưa commit, push, merge hay deploy.

### 12/12/2026 · Sửa hai P2 và một P3 từ lần kiểm tra trước merge

Đã mở lại Ticket 52 trên `codex/ui-52-user` tại `e36e42c`. Đối chiếu báo cáo trước merge, nhật ký kiểm thử và chín quan sát trên hai bản dựng. Các ca sau dùng Chromium với REST/SSE thật của môi trường thử. Viết test tái hiện trước khi sửa, giữ các kiểm tra cũ.

- **P2 · Mất phản hồi 202.** [Test mất 202](../../../client/tests/user.spec.ts) đợi máy chủ nhận tin nhắn rồi ngắt phản hồi cho trình duyệt. Trước sửa, Forward có ID B nhưng hiện “Xin chào” của A. Lượt đầu cũng làm Lịch sử báo trống. [Chat](../../../client/src/chat/Chat.tsx) đọc lại danh sách của tài khoản qua GET khi chưa xác nhận được lượt đầu, giữ bản nháp và khóa gửi lại. Back và Forward hai vòng rồi F5 đều khớp ID, nội dung và lựa chọn ở thanh bên. Mỗi lần Forward đọc tin nhắn B. Tổng cộng chỉ một POST tạo B và một POST tin nhắn cho B.
- **P2 · Rời Hỏi đáp khi đang tạo B.** [Test giữ phản hồi tạo hội thoại](../../../client/tests/user.spec.ts) đợi 201 rồi mới chuyển trang trước khi trả kết quả cho trình duyệt. Trước sửa, Back hoặc Forward trả về khung trống. [Mã tạm của yêu cầu tạo](../../../client/src/chat/Chat.tsx) phân biệt với bản nháp chưa gửi. Chỉ liên kết mục tương ứng với ID đã tạo, giữ nguyên lựa chọn A. Đạt cả khi Back trước hoặc sau phản hồi, F5 ở Lịch sử sau khi gửi xong, Back về Hỏi đáp và F5, hoặc Back về A rồi Forward sang B. Khi tải lại Lịch sử, chỉ khôi phục liên kết với ID có trong danh sách của chủ hiện tại. Không dùng localStorage hay sessionStorage.
- **P3 · Khôi phục bộ lọc.** [Test F5 tại chi tiết](../../../client/tests/user.spec.ts) trước sửa trả ngày hiện tại và mất số hiệu. [Tra cứu](../../../client/src/documents/Documents.tsx) lưu ngày và số hiệu trong URL danh sách, giữ truy vấn quay lại theo mục lịch sử. F5 ở chi tiết ngày 01/07/2025 vẫn hiện phiên bản 2. Quay lại kết quả trả đúng ngày 30/06/2025 và số hiệu `01/`, đúng một kết quả. F5 danh sách và mở lại hiện phiên bản 1. Không đổi trích dẫn cũ. Từ khóa, lĩnh vực và tình trạng vẫn chỉ giữ khi điều hướng trong cùng phiên giao diện.
- **Hai lỗi phát hiện khi rà lại.** [Mất hai GET liên tiếp](../../../client/tests/user.spec.ts) sau mất 202 từng khiến nút thử lại đọc A. Đã bỏ lựa chọn cũ khi cần tải lại danh sách, thử lại đọc B. [Giữ GET chưa trả](../../../client/tests/user.spec.ts) từng làm [Lịch sử](../../../client/src/chat/HistoryPage.tsx) và thanh bên báo trống. Nay Lịch sử thông báo đang tải, cả hai nơi chỉ báo trống sau khi có kết quả.
- **Bảo trì.** Dùng chung xử lý lỗi phiên và thông báo, hàm dựng URL chi tiết và bước giữ phản hồi POST trong test. Đổi tên trường xưng hô thành `formOfAddress`. Chọn bộ nhớ mẫu bằng mã riêng. Giữ lối vào Lịch sử từ Tài khoản, thao tác xuất và xóa chỉ xem trước trên trang Lịch sử. Hai follow-up của Ticket 51 về UUID cũ trong history.state và tên hỗ trợ của nút hồ sơ vẫn tách riêng.

**Nghiệm thu sau sửa trước merge · 6/6**

- **1 và 2 đạt.** REST/SSE 02, mất 202, mất SSE, Back/Forward lặp, F5, thử lại thủ công cùng Idempotency-Key, tìm theo tiêu đề và đổi tài khoản đều qua. Không thấy POST tự gửi lại, hội thoại hoặc tin nhắn trùng, nội dung hay GET tin nhắn của chủ cũ.
- **3 và 4 đạt.** Bộ lọc, hiệu lực, phiên bản, trích dẫn gốc và nguồn thiếu tệp đều đúng trong phạm vi mẫu. Ca đổi ngày rồi F5 ở chi tiết và quay lại khôi phục URL `#/documents?date=2025-06-30&number=01%2F`. Không phát sinh yêu cầu API từ thao tác mẫu.
- **5 và 6 đạt.** Xác thực, đổi mật khẩu và đăng xuất theo 01. Cài đặt mẫu không lưu. Phân biệt đang tải, lỗi, chưa có lịch sử và không tìm thấy. Có thể thử lại, bỏ lọc và quay lại.

**Kết quả và bằng chứng**

- Chromium qua [Compose thử riêng](../../../deploy/test-web.ps1) cổng 9443, đối chiếu SHA-256 khớp 62/62 tệp đầu vào. Lượt đầu 55/56, đăng xuất nhận 429 khi bốn bộ dùng chung IP. Chỉ tăng `IP_LIMIT` trong script thử từ 300 lên 600 mỗi 60 giây. 72 lần lấy mẫu chỉ đọc trên stack thử ghi nhận đỉnh 329. Mặc định Web vẫn là 120/IP và 60/tài khoản. Không thay đổi assertion, hạn mức từng tài khoản hoặc thời gian chờ.
- Lượt cuối **56/56 Playwright** trong 2,2 phút, gồm [01](../../../client/tests/identity.spec.ts) 13/13, [02](../../../client/tests/chat.spec.ts) 9/9, [51](../../../client/tests/shell.spec.ts) 4/4 và [52](../../../client/tests/user.spec.ts) 30/30. Tăng 7 ca của 52, mở rộng cả kiểm tra Forward sau POST chờ. Chín quan sát bổ sung đều đạt, gồm bốn tình huống chat trên mỗi bản dựng và một tình huống văn bản trên bản xem trước. Đã lưu 15 ảnh, `events.jsonl` đã ẩn ID và `test-results.txt` trong thư mục minh chứng cục bộ `fix-premerge-ticket-52` ngoài Git.
- `uv run --frozen pytest -q --tb=short` đạt **54/54** trong 64,87 giây. Chạy lại riêng 6 ca hạn mức và quyền sở hữu REST/SSE đạt **6/6**, đã tính trong 54 ca. Navigation **5/5**. TypeScript, Vite, Docker build mặc định, Docker Compose thử và `git diff --check` đạt. Hai chế độ npm audit báo 0 lỗ hổng. Vite và proxy mặc định mỗi bản có 23 tệp, không phát hiện fixture theo tên hoặc chuỗi đã quét. Vite còn hai cảnh báo `MODULE_LEVEL_DIRECTIVE` của lucide-react.
- Không sửa Backend, API, database hoặc dataset. Không thêm dependency, tích hợp model, triển khai 53–55, stage, commit, push, tạo PR, merge hay deploy. Giữ đủ 14 tệp sửa và 26 tệp mới, index trống. Không còn lỗi chặn nghiệm thu trong phạm vi UI-only của Ticket 52.

### 13/12/2026 · Sửa lỗi sau review cuối ngày 12/12

Mở lại 52 từ `done` về `in-progress` trên `codex/ui-52-user` tại `e36e42c`. Đã đọc báo cáo, kết quả và sự kiện trong `final-review-ticket-52`. Dùng [Playwright](../../../client/tests/user.spec.ts) với Chromium, REST/SSE thật của Compose thử riêng. Viết test đỏ trước khi sửa từng lỗi. Giữ nguyên các kiểm tra cũ, thêm kiểm tra khi GET chưa trả về và khi duyệt nhiều mục.

- **P2 · Forward sau F5 tại A.** Giữ phản hồi 201 tạo B, Back về A, trả 201, đợi 202 và SSE, tải lại A trước lần Forward đầu. Trước sửa nhận 0 tin nhắn ở B dù thanh bên đã có B. Mục B chỉ chứa mã tạo tạm và ID rỗng, liên kết tới ID thật mất khi React tải lại. [Chat](../../../client/src/chat/Chat.tsx) ghi kết quả 201 đến muộn vào mục lịch sử đang mở, giữ nguyên ID đang chọn, mang liên kết qua mục trung gian và đọc lại khi khởi động. Khôi phục theo đúng mã tạo và danh sách chủ hiện tại. Không suy đoán theo tiêu đề hoặc hội thoại mới nhất. Mã tạo tạm khác với Idempotency-Key của POST tin nhắn. Không đổi [REST/SSE 02](../../../client/src/transport/chat.ts), không tự gửi lại.
- **Kiểm chứng P2.** Bản mặc định và bản xem trước đều giữ A sau F5. Forward chỉ GET tin nhắn B. Trong lúc chờ, nội dung A biến mất. Khi hoàn tất, URL `#/chat`, ID, hai tin nhắn và mục được chọn cùng trỏ tới B. F5 B, Back A và Forward B tiếp tục đúng. Mỗi lần thử chỉ có một POST tạo B và một POST gửi tin nhắn B. Đạt cả hai thứ tự Back hai lần rồi tải lại trước hoặc sau khi đi qua mục trung gian và F5 ở Tài khoản trước khi Back về B.
- **P3 · Năm bộ lọc.** Trước sửa, mở chi tiết rồi Tài khoản → Back → Quay lại kết quả mất ba trường chỉ có trong React. [Tra cứu](../../../client/src/documents/Documents.tsx) giữ ngày, số hiệu trên URL, giữ bộ lọc và truy vấn trở về theo mục lịch sử có chủ. Sau sửa giữ đủ “hội thảo”, `01/`, “Cơ sở vật chất”, `effective`, `2025-06-30` và đúng một dòng 01/QĐ-MẪU. Từ khóa không vào URL. Đạt sau F5, Back, Forward, bỏ lọc tại mục khác và GET danh sách chat trả muộn khi đang mở chi tiết.
- **P3 · Báo sai.** Trước sửa còn hộp thoại B tại A, mất câu hỏi vì giao diện tìm lại câu hỏi trong danh sách của A. [Chat](../../../client/src/chat/Chat.tsx) giữ ID hội thoại và hai tin nhắn cùng `run_id` trong một lựa chọn có kiểu. Dùng ID tin nhắn đã tải, giữ định danh lượt của luồng SSE đến khi đọc bản lưu. [Hộp thoại](../../../client/src/chat/FeedbackDialog.tsx) yêu cầu câu hỏi gốc và đóng khi đổi hội thoại. Back chỉ GET A, Forward chỉ GET B. Mở lại không mang ghi chú hoặc nội dung của lượt khác. Gửi vẫn vô hiệu hóa.
- **Cách ly.** [AppShell](../../../client/src/app/AppShell.tsx) loại bộ lọc và liên kết tạo muộn khác chủ khi duyệt mục cũ. Test hai tài khoản không thấy từ khóa, tin nhắn hay yêu cầu đọc nội dung của chủ trước. Không dùng localStorage hoặc sessionStorage. Hai follow-up có từ [51](51-khung-ung-dung-va-dieu-huong.md) về UUID của trường `conversation` cũ và tên hỗ trợ của nút hồ sơ giữ riêng.
- **Standards.** Bỏ liên kết tới số dòng cũ, làm rõ cờ build và môi trường Compose trong [README](../../../README.md), đổi tên hàm khôi phục và lớp liên kết, dùng chung kiểm tra cặp POST, nội dung và ID. Chưa tách tệp trích dẫn vì đã có component riêng, không cần đổi kiến trúc. Đối chiếu [quyền dữ liệu](../../../docs/SECURITY.md) và [thiết kế Tài khoản](../../../docs/FUNCTIONAL_DESIGN.md), dùng lại [Xuất và Xóa mẫu](../../../client/src/chat/HistoryPage.tsx) ngay tại Tài khoản. Không gọi API, không thông báo thành công và không đổi cơ chế xác thực 01.

**Nghiệm thu lại sau review cuối · 6/6**

- **1 đạt.** [Hỏi đáp 02](../../../client/tests/chat.spec.ts) và 52 qua các ca REST/SSE, mất 202, đứt SSE, POST chờ khi đổi trang, Back/Forward và F5. Không có POST trùng hoặc căn cứ mẫu trên câu trả lời thật.
- **2 đạt.** Lịch sử lọc theo tiêu đề, mở đúng bản lưu chính chủ. Đổi tên, xuất, xóa và phản hồi chỉ xem trước. Đổi hội thoại không trộn câu hỏi, trả lời hay ghi chú.
- **3 đạt.** Năm bộ lọc và kết quả đúng sau điều hướng, F5 và GET trả muộn. Không hiện bản đang rà soát. Không phát sinh API từ tra cứu mẫu.
- **4 đạt.** Đúng phiên bản, nguồn và mốc hiệu lực. Thử ngày không hợp lệ, ngày nhuận, thay đổi ngày, văn bản sửa đổi, nguồn thiếu tệp và giữ trích dẫn cũ.
- **5 đạt.** [Xác thực 01](../../../client/tests/identity.spec.ts) và hồ sơ đúng chủ. Mật khẩu và đăng xuất giữ nguyên. Thông tin công tác, bộ nhớ và quyền dữ liệu mẫu chưa thực thi.
- **6 đạt.** Có trạng thái đang tải, trống, không kết quả, lỗi và cách khôi phục. Giữ thông báo khi nguồn chưa sẵn sàng. Kiểm tra [khung điều hướng 51](../../../client/tests/shell.spec.ts) và các màn hình chung ở 320, 390, 820, 1024 px.

**Bằng chứng ngày 13/12/2026**

- [Compose thử riêng](../../../deploy/test-web.ps1) cổng 9443, 62/62 tệp đầu vào khớp SHA-256. Hồi quy **65/65 Playwright** trong 2,2 phút gồm 01 đạt 13/13, 02 đạt 9/9, 51 đạt 4/4, 52 đạt 39/39. Tăng 9 ca của 52 và mở rộng ca hồ sơ. 12 tình huống trọng tâm chạy 3 vòng đạt **36/36** riêng, không cộng vào 65.
- `uv run --frozen pytest -q --tb=short` đạt **54/54** trong 69,02 giây bằng Testcontainers. [Navigation](../../../client/tests/navigation.unit.ts) đạt **5/5**. TypeScript, Vite mặc định và xem trước, Docker build, Compose và `git diff --check` đạt. Cả hai chế độ `npm audit` báo 0 lỗ hổng. Vite và Docker mặc định mỗi bản có 23 tệp, không thấy fixture theo tên và chuỗi đã quét. Vite còn hai cảnh báo `MODULE_LEVEL_DIRECTIVE` từ lucide-react.
- Lưu `Ticket-52.md`, `test-results.txt`, `events.jsonl` và 12 ảnh ở thư mục cục bộ `repair-final-ticket-52` cạnh báo cáo `final-review-ticket-52`, ngoài Git. Năm quan sát độc lập đạt trên Chromium, gồm hai bản dựng cho P2 và ba tình huống xem trước. Nhật ký mạng đã ẩn ID.
- Git vẫn ở `codex/ui-52-user`, HEAD, master và origin/master cùng `e36e42c`. 14 tệp sửa gồm 13 của 52 và 1 ghi chú riêng của 51. 26 tệp mới gồm 13 tệp client và 13 ảnh có sẵn. Index trống. Không sửa Backend, API, database hay dataset. Không đổi dependency, tích hợp model, làm 53–55, commit, push, tạo PR, merge hay deploy. Không còn lỗi chặn đã biết trong phạm vi 52.

<a id="review-52"></a>

### 13/12/2026 · Mở lại sau review độc lập và duyệt phân công

**done → needs-triage.** Giữ nguyên hồ sơ 6/6 và 65/65 trên `codex/ui-52-user`. Đã có chat, lịch sử, tra cứu, chi tiết, hồ sơ và bản xem trước Memory, Feedback. Sáu ô gốc trong bản tracker từ master chờ kiểm lại. Các kết luận đủ điều kiện trước đây chỉ áp dụng cho lần kiểm đã ghi. Chưa mở 55.

Theo [review §7.1](../reviews/ticket-ownership-audit.md#state), còn các trường hợp sau.

- **P2 E1–E2** · 201 đến muộn, qua Lịch sử và Tài khoản, Back rồi F5 tại Lịch sử và Back tiếp cho chat trống thay vì đọc B trên cả hai bản.
- **P2 E4** · Đã biết ID B, mất 202 và GET danh sách lỗi. Forward thiếu GET tin B và cách thử đọc lại.
- **P2 E3, E6** · Sau đăng xuất, Back hoặc F5 còn thông tin chủ, khóa và ID tạo hoặc từ khóa trong trạng thái lịch sử.
- **P2 E5** · Sau khi đổi tài khoản, số hiệu và ngày của người trước còn trong URL và bộ lọc.
- **P3 E7** · GET mô phỏng trang cắt đôi lượt khiến nút Báo sai bật nhưng không mở. Ẩn hoặc vô hiệu hóa có giải thích khi thiếu cặp.

52 thiết kế lại trạng thái trang và cách ly theo phiên. 51 xử lý tuyến chung. Chuyển đối soát và chống trùng server cho 04, quản lý phiên và khóa cho 29. Chưa có bằng chứng khắc phục các biến thể trên. Liên kết lịch sử tới mã, ảnh và hướng dẫn trước mốc này lấy gốc tại bản làm việc Ticket 52, xem [kiểm kê](../reviews/repository-file-audit.md#lich-su).

### 13/12/2026 · Nghiệm thu lại theo cce64ef

**UI Acceptance: PASS cho 52. Functional Acceptance: DEFERRED.** Sáu tiêu chí gốc dùng Web 01–02 và bản xem trước có nhãn. Chưa nghiệm thu API mới, lưu trữ mã hóa thật hoặc tính đúng của câu trả lời pháp lý. Các số bên dưới thuộc mã đã kiểm lại, tách khỏi biên bản trước khi mở lại ticket.

**Bảo toàn.** `codex/ui-52-user` tại `e36e42c`. `master` và `origin/master` cùng `cce64ef`, chênh lệch chỉ Markdown. Trước sửa có 14 file modified và 27 untracked. [Manifest 40 file](../evidence/52/acceptance-20261213/before-40.sha256) khớp SHA-256 trong audit `897c8483b348b8cc9f56f9aca97c29e82c18c01e0e37b7f1f856e5baf4528352`. File thứ 41 là audit trùng blob master. Có bản trước sửa của 41/41 bên ngoài repo. Đối chiếu lại 13 ảnh gốc, ghi chú 51 và toàn bộ Comments cũ. Index trống.

**Môi trường.** Web USER và hồi quy ADMIN, LEGAL_OFFICER, chế độ USER. Chromium chạy nền qua Caddy TLS localhost 9443, FastAPI, REST/SSE 01–02 và PostgreSQL 17.11 trong Compose thử riêng. Docker 29.10.1, Compose 5.8.1, Node 24.15.0, Vite 8.4.2. Mỗi lần chạy dùng bản sao đầu vào, DB thử mới và thư mục ảnh riêng. Không chỉnh hạn mức. [Biên bản và kết quả chi tiết](../evidence/52/acceptance-20261213/checks.md) · [Ảnh mới](../evidence/52/acceptance-20261213/).

**Trạng thái.** Vòng đời khung đã xác minh qua 01 giới hạn dữ liệu RAM. Khi tháo khung, hủy đọc và theo dõi lượt gửi, bỏ ánh xạ và dữ liệu riêng. Lần đọc có đích và số thứ tự riêng. Mỗi tab có tối đa một thao tác gửi, đối chiếu đối tượng thao tác, hội thoại và run. Không dùng tiêu đề hoặc thứ tự để đoán. Bộ lọc, chi tiết và liên kết tạo muộn dùng tham chiếu ngẫu nhiên. Không lưu lời hỏi, câu trả lời hay token để phát lại. Chưa cấp khóa, chọn thuật toán hay gọi API mới.

| Ca | Cách tái hiện và lỗi trước sửa | Kết quả sau sửa |
|---|---|---|
| E1–E2 · P2 | Ở A, tạo B, giữ 201, sang Lịch sử rồi Tài khoản. Thả 201, đợi 202 và SSE, Back, F5 tại Lịch sử rồi Back. Trước đây chat trống. | Tab còn sống mở đúng B. Sau F5 [thiếu khóa](../evidence/52/acceptance-20261213/failclosed-e1.png) báo chưa xác định và cho chọn lại. Với bộ giả lập phiên hợp lệ, [đọc trực tiếp B](../evidence/52/acceptance-20261213/doubleAccept-e1.png) và [F5 ngay ở B](../evidence/52/acceptance-20261213/doubleAccept-known.png) khi GET danh sách lỗi. Kiểm đúng ID, đúng hai tin, chỉ một POST tạo và một POST gửi. |
| E3, E6 · P2 | Đăng xuất ở Tài khoản, Back, đăng nhập người khác, Back, Forward, F5. Trước đây còn documentResults và completedCreation. Khi người mới đang xem B, Back đến mục chưa xác minh từng giữ nguyên B. | [Chặn mục chưa xác minh](../evidence/52/acceptance-20261213/switch-e3.png), không gọi GET tin cũ. [Đăng xuất thật khi SSE đang chờ](../evidence/52/acceptance-20261213/logout-e6.png) rồi đăng nhập B và nhả luồng, không hiện dữ liệu A. Kiểm riêng tín hiệu signed-out mô phỏng từ tab thứ hai khi chờ 201 và SSE, đổi người khi xác minh lại và đăng nhập lại chính tài khoản cũ. |
| E4 · P2 | Back về A khi chờ 201 của B, làm mất 202 sau khi server nhận và làm lỗi GET danh sách. Forward từng không đọc được tin. Khi hỏi cùng nội dung ở A, khóa tin B từng bị dùng lại. | [Đọc B và báo chưa xác nhận](../evidence/52/acceptance-20261213/review52-e4.png). Thử đọc lại chỉ GET. Thao tác mới tại A dùng khóa riêng, thử lại thủ công cùng tin của 02 giữ khóa. Đã cập nhật assertion mâu thuẫn về GET danh sách, vẫn kiểm ID, nội dung và số POST. Kiểm thêm GET A muộn, đổi liên tục, Forward trước 201, mất 201 và F5 khi chờ 201, 202, SSE. |
| E5 · P2 | Nhập năm trường, mở chi tiết, Back, F5, đổi người. Trước đây số hiệu và ngày trong URL, ba trường còn lại trong history. URL cũ còn áp dụng ngày của người trước. | Không còn năm giá trị ở URL, history.state, localStorage hoặc sessionStorage. Bỏ tham số cũ, ngày sai không hiện kết luận. [Thiếu khóa](../evidence/52/acceptance-20261213/review52-e5.png) cho thử đọc lại hoặc tra cứu mới. Bộ giả lập khôi phục [đủ năm trường](../evidence/52/acceptance-20261213/doubleAccept-docs.png) và [đúng phiên bản với ngày chi tiết riêng](../evidence/52/acceptance-20261213/doubleAccept-version.png). Không gọi API tra cứu bằng dữ liệu cũ. |
| E7 · P3 | Cắt GET còn câu trả lời lẻ. Nút Báo sai từng bật. Thử thêm một run có hai câu hỏi. | [Ẩn nút kèm lý do](../evidence/52/acceptance-20261213/review52-e7.png). [Cửa sổ 200 tin mô phỏng](../evidence/52/acceptance-20261213/window200.png) có một đáp lẻ, 99 cặp, một hỏi đang chờ. Chỉ 99 cặp có nút. Kiểm thêm chỉ hỏi, khác run, run không duy nhất, đổi hội thoại, bỏ ghi chú, đúng một cặp và không có POST Feedback. |

**Tám nhóm đã kiểm**

1. [Chat và tiến trình](../evidence/52/acceptance-20261213/user-chat-progress.png), chọn và chuyển hội thoại, đang tạo, chưa xác nhận, [hội thoại đã tạo nhưng chưa có tin](../evidence/52/acceptance-20261213/empty-b.png), [mất SSE](../evidence/52/acceptance-20261213/chat-offline.png). Không gắn trích dẫn mẫu vào câu trả lời thật.
2. [J1 ở 320 px](../evidence/52/acceptance-20261213/review52-j1-320.png), chờ, quá tải, ngắt, dừng, làm rõ, bổ sung riêng, hết hạn.
3. [J2 theo từng vế](../evidence/52/acceptance-20261213/scenario-partial.png), đủ, thiếu, hỏi lại, chưa thể kết luận và lỗi nguồn.
4. [Áp dụng, xung đột, liên hệ](../evidence/52/acceptance-20261213/scenario-conflict.png), chung và riêng, hỏi thay, ngày xét, sửa đổi, chuyển tiếp, ba trạng thái đầu mối. F-08 giữ vị trí chờ duyệt câu chữ.
5. [Quy trình, hồ sơ và biểu mẫu](../evidence/52/acceptance-20261213/scenario-procedure.png) minh họa bước đã biết, ghi rõ giới hạn về hồ sơ và biểu mẫu.
6. [Tra cứu](../evidence/52/acceptance-20261213/user-documents.png), [chi tiết J3](../evidence/52/acceptance-20261213/user-detail.png), [trích dẫn gốc](../evidence/52/acceptance-20261213/user-citation.png), lỗi nguồn, rỗng, không khớp và thiếu tệp.
7. [Lịch sử](../evidence/52/acceptance-20261213/user-history.png), lọc tiêu đề, thao tác mẫu, [hồ sơ và Cài đặt](../evidence/52/acceptance-20261213/user-settings.png), mật khẩu, đăng xuất và lựa chọn xóa bộ nhớ.
8. [Feedback J5](../evidence/52/acceptance-20261213/user-feedback.png), bốn loại, ghi chú, đối tượng nhận, đủ, thiếu và lỗi khi tìm lại. [Bản hẹp](../evidence/52/acceptance-20261213/feedback-320.png) cuộn nội dung và giữ nút Hủy trong khung. Gửi thật vẫn bị khóa.

**Kiểm thử.** Red → Green gồm cả hai ca hồi quy phát hiện khi kiểm lại danh sách và ngày xét. Unit 15/15, TypeScript đạt, Vite production đạt, npm audit báo 0 lỗ hổng, pytest 54/54. Không sửa Python nên không chạy Ruff và mypy. Hai lượt `deploy/test-web.ps1` độc lập đều đạt 89/89 trên [cùng 61 tệp đầu vào](../evidence/52/acceptance-20261213/inputs.sha256). Riêng production 16/16, kiểm 23 tệp build không thấy fixture hay cơ chế bật mẫu. Kiểm giả lập phiên có mẫu 4/4, tắt mẫu 2/2. Kiểm 320, 390, 768, 820, 1024, 1440 px, tràn ngang, Tab, Enter, Escape, hoàn trả focus, tên hỗ trợ, giảm chuyển động và tương phản. [51 ảnh và SHA-256](../evidence/52/acceptance-20261213/results.sha256).

**Giới hạn tích hợp.** 04 còn đối soát mất 201/202, chống trùng hai POST, nối và dừng thật. 29 chưa cấp login_session_id, quyền và khóa. Chưa kiểm IndexedDB mã hóa thật, cấp lại, thu hồi hay đồng bộ khóa giữa các tab. Bộ giả lập chỉ dùng RAM trong phép thử riêng. 22 còn phân trang và lấy đủ cặp, 28 còn gửi và tìm lại thật. Hai follow-up của 51 giữ nguyên. Tuyến cũ còn `history.state.conversation`, không đủ chứng minh cùng phiên sau F5. Nếu không có liên kết đã xác minh, phải kiểm quyền qua danh sách hoặc báo chưa xác định. axe ghi nhận `label-content-name-mismatch` của `.shell-account` trên desktop. Chưa đóng các việc này. Mobile 55 có nghiệm thu riêng.

### 13/12/2026 · Review độc lập cuối cùng và kiểm thử xuất bản trên base `cce64ef`

**Phạm vi và nhánh.** Chuyển sạch các tệp thuộc Ticket 52 từ nhánh gốc `codex/ui-52-user` (`e36e42c`) sang nhánh xuất bản `codex/ui-52-user-release` trên base `origin/master` mới nhất (`cce64ef55e704d000862689c30947eb2ebc732e7`). Giữ nguyên toàn bộ tài liệu tracker, ownership audit, Ticket 51, Ticket 53–55, Backend và dataset; bảo toàn nguyên vẹn Worktree gốc (manifest SHA-256 134 tệp).

**Kết quả review độc lập cuối cùng.**
- **Hai trục Standards & Spec + 15 kiểm tra an toàn:** **0 Blocking · 0 Major · 0 P2 mới.**
- **Spec (1 Minor đã xử lý):** Cập nhật dòng tóm tắt đầu tệp `52-ui-user.md` để khớp `Status: done` (UI First) và phân biệt rõ `UI Acceptance: PASS` với `Functional Acceptance: DEFERRED`.
- **Standards (3 Minor không chặn, giữ nguyên để không làm lệch 61 tệp đã kiểm):** `initialFilters.date` gọi `today()` lúc nạp module trong `Documents.tsx`; truyền trực tiếp `steps` ở sự kiện kết thúc `run.completed` trong `Chat.tsx`; độ dài hàm `useChat`.
- **Ranh giới:** Tách Session / Viewing / Send Operation (`Chat.tsx`, `SessionViews`); chặn ghi đè bất đồng bộ; Back/Forward/F5 và E1–E7 đạt trong giới hạn 01–02 và fixture cô lập; không lưu khóa rõ vào IndexedDB/storage/URL; không truyền khóa qua `BroadcastChannel`; `AppShell.tsx` chỉ giữ thay đổi phục vụ 52; giữ nguyên 2 follow-up của Ticket 51.

**Kết quả kiểm thử trên Worktree xuất bản (`codex/ui-52-user-release`).**

| Hạng mục | Kết quả | Ghi chú |
|---|---|---|
| Unit test | **15/15 đạt** | `navigation.unit.ts` (5/5) + `sessionViews.test.ts` (10/10) |
| Pytest | **54/54 đạt** | `uv run --frozen pytest -q` (59,24s) |
| Playwright Compose lượt 1 | **89/89 đạt** | `deploy/test-web.ps1` (3,4 phút), gồm E1–E7, race, cách ly tài khoản, 320–1440 px |
| Playwright Compose lượt 2 | **89/89 đạt** | `deploy/test-web.ps1` (3,5 phút) |
| Playwright production | **16/16 đạt** | `VITE_UI_PREVIEW=0`, giữ nguyên hạn mức mặc định 120/60 (chạy 2 lô 8+8 độc lập: 25,6s + 19,5s) + xác minh `#/documents` bản mặc định không lộ fixture |
| Production build | **Đạt · 0 fixture** | 23 tệp trong `client/dist`, không chứa chuỗi hay tệp fixture |
| TypeScript | **Đạt** | `npm --prefix client run typecheck` |
| Vite build | **Đạt** | 299ms (còn 2 cảnh báo `MODULE_LEVEL_DIRECTIVE` sẵn có của `lucide-react`) |
| `npm audit` | **0 lỗ hổng** | Cả `audit` và `audit --omit=dev` |
| `git diff --check` | **Đạt** | Không lỗi khoảng trắng thừa hay dấu xung đột |

**Bằng chứng & đối chiếu SHA-256.** [40 tệp trước sửa](../evidence/52/acceptance-20261213/before-40.sha256) · [61 tệp đầu vào](../evidence/52/acceptance-20261213/inputs.sha256) · [51 ảnh & SHA-256](../evidence/52/acceptance-20261213/results.sha256) · [28 tệp mã/tài liệu xuất bản](../evidence/52/acceptance-20261213/release-files.sha256).

**Xác nhận mức nghiệm thu.** **UI Acceptance: PASS** (6/6 tiêu chí gốc, 8/8 nhóm giao diện). **Functional Acceptance: DEFERRED** — chưa hoàn thành chống trùng hai POST thật và GET đối soát thật (Ticket 04), phân trang lịch sử thật và lấy đủ cặp (Ticket 22), API Feedback thật (Ticket 28), và `login_session_id` + IndexedDB mã hóa thật (Ticket 29).

<a id="final-52"></a>

### 14/12/2026 · Kiểm lại trong bản tổng nghiệm thu UI First

**UI Acceptance PASS** · 6/6 tiêu chí, 8/8 nhóm. Đã kiểm lại Chat và USER với các ca đăng nhập lại cùng chủ, đối chiếu danh sách khi Back và Forward qua Lịch sử sau F5 ở mục khác chủ. Đọc đúng bản lưu, không tự POST lại khi 201, 202 hoặc SSE bị gián đoạn. Kiểm về qua menu, Back, Forward, F5, đổi chủ và lỗi danh sách sau sửa 51. Đối soát, lịch sử đầy đủ, Feedback và khóa phiên thật chờ 04, 22, 28, 29. [Báo cáo chung](../reviews/ui-first-final-acceptance.md) ghi kết quả sau [sửa P2/P3 của 51](51-khung-ung-dung-va-dieu-huong.md#follow-up-51). Functional Acceptance của phần chưa tích hợp DEFERRED.

### Tích hợp Ticket 29 · 22/12/2026

Giới hạn RAM tại thời điểm nghiệm thu UI First chỉ còn áp dụng cho bản rõ của khóa chống trùng và khóa giải mã. 29 nối kho mã hóa, năm trường lọc cùng màn chi tiết trong luồng tra cứu mẫu và hồ sơ thật ở bản thường. Dữ liệu văn bản thật vẫn chờ ticket sở hữu. Xem [kết quả 29](../evidence/29/README.md) và [ADR-0006](../../../docs/adr/0006-khoi-phuc-phien-web.md).
