# Kiểm lại giao diện USER · 13/12/2026

Dùng [đầu vào SHA-256](inputs.sha256) cho hai lượt độc lập. Bản trước khi làm có [40 file](before-40.sha256) của hai ticket và một bản audit trùng master. Tên nhánh, môi trường, phân công và các giới hạn tích hợp ghi trong [Comments 52](../../../issues/52-ui-user.md#comments). Không dùng kết quả lần chạy bị ngắt hoặc các ảnh cũ để kết luận.

## Phạm vi và cách kiểm

- Chạy `node --test client/tests/*.unit.ts client/tests/sessionViews.test.ts` với 5 ca điều hướng, 10 ca khôi phục. Kiểm thành công, thiếu khóa, sai phiên, kho bị chặn, dữ liệu hỏng, hết dung lượng, hết phiên, đăng nhập lại, đổi người và liên kết B sau 201 muộn. Các lỗi kho do bộ giả lập tạo.
- Chạy `npm --prefix client run typecheck`, `npm --prefix client run build` sang thư mục riêng với cấu hình mặc định và `npm --prefix client audit`. Kết quả TypeScript và Vite đạt, audit có 0 lỗ hổng được báo. Kiểm tên tệp, nội dung HTML, JS, CSS, JSON và TXT trong build. Trong 23 tệp không có tài sản mẫu, câu mẫu, nhãn xem trước, VITE_UI_PREVIEW hay điểm nối bộ giả lập. Kiểm thêm bằng tải đúng JS và CSS đã build vào trình duyệt. [Tra cứu bản mặc định](axe-true.png) · [Tra cứu có mẫu](axe-false.png) · [Mất 202 trên bản mặc định](production-e4.png).
- Chạy `uv run --frozen pytest -q` đạt 54/54. Không sửa Python nên không chạy Ruff, mypy. Chạy `deploy/test-web.ps1` qua hai dự án Compose thử riêng. Giữ nguyên các giới hạn có sẵn. Mỗi lượt tạo PostgreSQL riêng, chạy Caddy TLS và dùng một worker Playwright. Kết quả chi tiết ở cuối.
- Dùng 320, 390, 768, 820, 1024 và 1440 px. Kiểm cuộn ngang, tên nút, Tab, Enter, Escape, focus trong hộp thoại và sau khi đóng, giảm chuyển động và tương phản. Thử cả ba kết quả tìm lại của J5. axe-core 4.14.1 kiểm 21 trạng thái ở 1440 × 900, gồm cả bản mặc định và bản xem trước. Hộp thoại đạt, 20 màn hình có cùng một cảnh báo `label-content-name-mismatch` ở `.shell-account` của 51. Không có loại vi phạm khác trong phép quét. Đây không phải chứng nhận WCAG.
- Ảnh J1 có chiều cao 900 px. Ảnh J5 có chiều cao 720 px ở 320 và 390, 900 px ở các cỡ còn lại. Các ảnh E1–E7 chính dùng 1440 × 900. Ảnh J1 và J5 lần lượt có tiền tố `review52-j1-` và `feedback-`.

## Kiểm khôi phục cô lập

Giữ hai cổng `SessionKeyProvider` và `EncryptedSessionStore` trống trong sản phẩm. Ở bản sao thử riêng, cung cấp định danh phiên giả cố định và một handle trong RAM. Cổng đọc và ghi gọi hai hàm Playwright, dùng Map riêng của từng ca trong tiến trình kiểm thử để giữ dữ liệu qua F5. Không tạo khóa mật mã, không lưu dữ liệu mô phỏng trong trình duyệt. Không có đường bật giả lập trong sản phẩm.

- Trì hoãn phản hồi 201 thật bằng route.fetch. Đi qua hai màn hình trước khi trả 201 cho trang, chờ SSE, Back, F5, chặn danh sách rồi Back. Đối chiếu ID tạo, GET tin và số POST. Kiểm cả khi [có bản xem trước](doubleAccept-e1.png) và [không có bản xem trước](keyAccept-e1.png).
- Khi B đã hiện, chặn GET danh sách và F5. Hai bản thử [có mẫu](doubleAccept-known.png) và [không có mẫu](keyAccept-known.png) đều đọc đúng hai tin, không phát lại POST hội thoại.
- Lọc từ khóa “hội thảo”, số hiệu “01/”, lĩnh vực “Cơ sở vật chất”, trạng thái có hiệu lực, ngày 30/06/2025. Ở chi tiết đổi ngày sang 01/07/2025, F5 và chọn Thử đọc lại. Kiểm [phiên bản 2](doubleAccept-version.png), quay về kết quả rồi F5 và kiểm [đủ năm trường](doubleAccept-docs.png). Ca không có khóa giữ riêng [màn hình không thể khôi phục](review52-e5.png).
- Kiểm tài khoản người dùng mới, cùng tài khoản sau đăng nhập lại, GET cắt cửa sổ 200 tin và [hội thoại chưa có câu đầu](empty-b.png). Các ca độc lập được ghi riêng, không cộng vào tổng 89.

## Red → Green → Refactor

Các lỗi trước sửa gồm ghép đáp lẻ, chưa có tương tác mẫu J1, J2 và J5, không chuyển được về A khi chờ 201, mất B khi Forward hoặc F5, và thông tin lọc còn đọc được. Khi kiểm thêm, phát hiện mục cũ giữ nhầm B, hai câu hỏi cùng run, dùng lại khóa tin B tại A, ngày cũ trong URL và mất liên kết đọc trực tiếp sau F5. Tách quyền sở hữu trạng thái, dùng số thứ tự lần đọc và đối tượng thao tác gửi riêng, cô lập bộ lọc theo phiên và yêu cầu cặp duy nhất. Không thêm API hoặc dependency.

Lượt 87/89 trước khi chốt còn lỗi tự xóa cảnh báo khi danh sách không tải được và lỗi thay ngày không hợp lệ bằng hôm nay khi bỏ tham số cũ. Sau sửa, nhóm danh sách đạt 10/10, ngày và bộ lọc đạt 6/6. Các ca dưới đây được chạy lại trên bản cuối.

## Kiểm riêng trên trình duyệt

- Bản production mặc định đạt 16/16.
- Quét axe và kiểm bản mặc định đạt 2/2.
- Giả lập phiên, có bản xem trước đạt 4/4.
- Giả lập phiên, tắt bản xem trước đạt 2/2.
- Cửa sổ 200 tin, J5 và đăng nhập lại đạt 3/3.
- B đã tạo, chưa có tin đầu đạt 1/1.
- Chụp lại E1, E2, E3 và E6 đạt 4/4.

## Hai lượt Compose

- Lượt A đạt 89/89 trong 3.8m. SHA-256 nhật ký gốc `e3af83b4ed9bd6970c6ded394d80cbdcb98f0dcff2581be018cf94ea2dbf4db8`.
- Lượt B đạt 89/89 trong 3.5m. SHA-256 nhật ký gốc `469a40c37353d8f7991707dd418db8a070df30af226d6f97a1a86f340a2a9ac5`.

| STT | Tệp kiểm thử | Ca | Lượt A | Lượt B |
|---|---|---|---|---|
| 1 | [chat · 11](../../../../../client/tests/chat.spec.ts#L11) | Hỏi, nhận SSE và đọc lại đúng hội thoại | Đạt · 2.5s | Đạt · 2.4s |
| 2 | [chat · 40](../../../../../client/tests/chat.spec.ts#L40) | Đọc tin nhắn an toàn trên tablet và điện thoại | Đạt · 3.1s | Đạt · 2.9s |
| 3 | [chat · 78](../../../../../client/tests/chat.spec.ts#L78) | Mất SSE chỉ tải lại lịch sử, không gửi lại câu hỏi | Đạt · 1.7s | Đạt · 1.7s |
| 4 | [chat · 98](../../../../../client/tests/chat.spec.ts#L98) | Gửi lại sau khi mất phản hồi 202 giữ cùng khóa và chỉ một lượt | Đạt · 2.2s | Đạt · 2.0s |
| 5 | [chat · 120](../../../../../client/tests/chat.spec.ts#L120) | Đổi tài khoản khi làm mới không gửi câu hỏi cho chủ mới | Đạt · 3.4s | Đạt · 3.2s |
| 6 | [chat · 142](../../../../../client/tests/chat.spec.ts#L142) | Tải lại giữ đúng hội thoại đã chọn kể cả khi có lượt mới hơn | Đạt · 2.4s | Đạt · 2.1s |
| 7 | [chat · 158](../../../../../client/tests/chat.spec.ts#L158) | Lỗi proxy trả HTML hoặc thân rỗng trên SSE không lộ SyntaxError | Đạt · 2.7s | Đạt · 2.3s |
| 8 | [chat · 175](../../../../../client/tests/chat.spec.ts#L175) | Lượt cũ bị kẹt running không khóa vĩnh viễn ô nhập chat | Đạt · 3.1s | Đạt · 1.9s |
| 9 | [chat · 196](../../../../../client/tests/chat.spec.ts#L196) | Đăng xuất xóa history.state để tài khoản sau tự chọn hội thoại | Đạt · 5.9s | Đạt · 4.7s |
| 10 | [identity · 11](../../../../../client/tests/identity.spec.ts#L11) | Đăng nhập trên máy tính, tablet và điện thoại | Đạt · 3.4s | Đạt · 2.6s |
| 11 | [identity · 43](../../../../../client/tests/identity.spec.ts#L43) | Chỉ lưu đồng ý sau xác nhận, khôi phục hồ sơ và đăng xuất | Đạt · 3.8s | Đạt · 3.0s |
| 12 | [identity · 74](../../../../../client/tests/identity.spec.ts#L74) | Đổi mật khẩu, chấm dứt phiên và dùng mật khẩu mới | Đạt · 6.4s | Đạt · 4.1s |
| 13 | [identity · 113](../../../../../client/tests/identity.spec.ts#L113) | Proxy trả lỗi có mã yêu cầu khi nội dung quá lớn | Đạt · 619ms | Đạt · 419ms |
| 14 | [identity · 126](../../../../../client/tests/identity.spec.ts#L126) | Lỗi khôi phục phiên được thông báo cho trình đọc màn hình | Đạt · 355ms | Đạt · 299ms |
| 15 | [identity · 140](../../../../../client/tests/identity.spec.ts#L140) | Ẩn hồ sơ cũ khi xác minh lại phiên lỗi offline | Đạt · 2.8s | Đạt · 2.8s |
| 16 | [identity · 140](../../../../../client/tests/identity.spec.ts#L140) | Ẩn hồ sơ cũ khi xác minh lại phiên lỗi 429 | Đạt · 2.9s | Đạt · 2.8s |
| 17 | [identity · 166](../../../../../client/tests/identity.spec.ts#L166) | Viền ô nhập đủ tương phản và tôn trọng giảm chuyển động | Đạt · 798ms | Đạt · 594ms |
| 18 | [identity · 187](../../../../../client/tests/identity.spec.ts#L187) | Đồng bộ đăng nhập và đổi tài khoản mà không truyền dữ liệu riêng | Đạt · 3.2s | Đạt · 2.7s |
| 19 | [identity · 219](../../../../../client/tests/identity.spec.ts#L219) | Hai tab cùng tải vẫn khôi phục đúng hồ sơ | Đạt · 3.0s | Đạt · 3.4s |
| 20 | [identity · 247](../../../../../client/tests/identity.spec.ts#L247) | Đã đăng nhập nhưng mất kết nối khi tải hồ sơ thì được thử lại | Đạt · 1.3s | Đạt · 1.7s |
| 21 | [identity · 260](../../../../../client/tests/identity.spec.ts#L260) | Không xác nhận thay tài khoản khác khi tải hồ sơ lỗi offline | Đạt · 2.2s | Đạt · 2.5s |
| 22 | [identity · 260](../../../../../client/tests/identity.spec.ts#L260) | Không xác nhận thay tài khoản khác khi tải hồ sơ lỗi 429 | Đạt · 2.8s | Đạt · 2.3s |
| 23 | [shell · 22](../../../../../client/tests/shell.spec.ts#L22) | Điều hướng theo 3 vai trò và chặn truy cập trực tiếp ngoài quyền | Đạt · 6.8s | Đạt · 5.8s |
| 24 | [shell · 109](../../../../../client/tests/shell.spec.ts#L109) | ADMIN chuyển sang chế độ USER và quay lại không gọi API đổi vai trò | Đạt · 2.0s | Đạt · 2.0s |
| 25 | [shell · 174](../../../../../client/tests/shell.spec.ts#L174) | Responsive 320–1440, thu gọn sidebar, ngăn kéo, bàn phím, focus và giảm chuyển động | Đạt · 4.2s | Đạt · 4.2s |
| 26 | [shell · 372](../../../../../client/tests/shell.spec.ts#L372) | Trạng thái lỗi tải chat và cách ly hoàn toàn giữa hai tài khoản | Đạt · 3.7s | Đạt · 3.5s |
| 27 | [user · 20](../../../../../client/tests/user.spec.ts#L20) | Tiến trình đúng từng lượt SSE, không thêm bước kiểm chứng khi nguồn chưa sẵn sàng | Đạt · 2.2s | Đạt · 2.1s |
| 28 | [user · 55](../../../../../client/tests/user.spec.ts#L55) | Báo sai chỉ xem trước lượt được chọn và không gửi nội dung | Đạt · 2.6s | Đạt · 2.1s |
| 29 | [user · 89](../../../../../client/tests/user.spec.ts#L89) | Báo sai tại B rồi Back về A đóng phản hồi, Forward không trộn lượt | Đạt · 2.2s | Đạt · 1.8s |
| 30 | [user · 174](../../../../../client/tests/user.spec.ts#L174) | Lọc đủ năm trường, mở chi tiết, sang Tài khoản rồi Back giữ kết quả, F5 thiếu khóa không đọc dữ liệu | Đạt · 2.6s | Đạt · 2.3s |
| 31 | [user · 206](../../../../../client/tests/user.spec.ts#L206) | Đổi tài khoản rồi Back không khôi phục từ khóa tra cứu của chủ cũ | Đạt · 2.8s | Đạt · 3.0s |
| 32 | [user · 230](../../../../../client/tests/user.spec.ts#L230) | GET lịch sử trả muộn khi ở chi tiết không xóa năm bộ lọc văn bản | Đạt · 1.9s | Đạt · 2.4s |
| 33 | [user · 253](../../../../../client/tests/user.spec.ts#L253) | Quay lại giữ ngày lọc và số hiệu riêng tư, F5 không có khóa | Đạt · 1.6s | Đạt · 2.1s |
| 34 | [user · 301](../../../../../client/tests/user.spec.ts#L301) | Mất phản hồi 202 ở lượt đầu vẫn tìm thấy bản lưu trong Lịch sử | Đạt · 1.9s | Đạt · 2.0s |
| 35 | [user · 328](../../../../../client/tests/user.spec.ts#L328) | Review52 E4 Mất phản hồi 202 và lỗi tải danh sách khi Forward, thử lại đọc đúng B | Đạt · 2.1s | Đạt · 2.0s |
| 36 | [user · 358](../../../../../client/tests/user.spec.ts#L358) | Mất phản hồi 202 rồi Back, Forward và F5 vẫn mở đúng hội thoại, không gửi lại | Đạt · 2.5s | Đạt · 2.4s |
| 37 | [user · 424](../../../../../client/tests/user.spec.ts#L424) | Sang Lịch sử khi POST đang chờ, Back trước khi tạo xong và F5 ở Hỏi đáp | Đạt · 2.1s | Đạt · 2.2s |
| 38 | [user · 424](../../../../../client/tests/user.spec.ts#L424) | Sang Lịch sử khi POST đang chờ, Back sau khi tạo xong và F5 ở Hỏi đáp | Đạt · 2.3s | Đạt · 2.1s |
| 39 | [user · 424](../../../../../client/tests/user.spec.ts#L424) | Sang Lịch sử khi POST đang chờ, Back sau khi tạo xong và F5 ở Lịch sử và F5 ở Hỏi đáp | Đạt · 2.5s | Đạt · 2.6s |
| 40 | [user · 462](../../../../../client/tests/user.spec.ts#L462) | F5 tại Tài khoản sau POST chờ rồi Back cần chọn lại đúng B | Đạt · 2.2s | Đạt · 2.3s |
| 41 | [user · 485](../../../../../client/tests/user.spec.ts#L485) | F5 tại A trước Forward yêu cầu chọn lại B khi thiếu khóa | Đạt · 2.6s | Đạt · 2.6s |
| 42 | [user · 539](../../../../../client/tests/user.spec.ts#L539) | F5 trước A rồi Forward qua A đến B yêu cầu chọn lại khi mất liên kết | Đạt · 2.7s | Đạt · 2.4s |
| 43 | [user · 539](../../../../../client/tests/user.spec.ts#L539) | Back hai lần trước 201, Forward qua A rồi F5 tại A trước Forward đến B | Đạt · 2.7s | Đạt · 2.3s |
| 44 | [user · 584](../../../../../client/tests/user.spec.ts#L584) | Back khi POST tạo hội thoại đang chờ không ghi đè lựa chọn vừa khôi phục | Đạt · 2.3s | Đạt · 2.5s |
| 45 | [user · 615](../../../../../client/tests/user.spec.ts#L615) | Thử lại danh sách không xóa cảnh báo mất SSE của hội thoại hiện tại | Đạt · 2.3s | Đạt · 2.3s |
| 46 | [user · 640](../../../../../client/tests/user.spec.ts#L640) | Đổi tài khoản không dùng liên kết tạo muộn của chủ cũ khi Back về A | Đạt · 2.9s | Đạt · 2.9s |
| 47 | [user · 666](../../../../../client/tests/user.spec.ts#L666) | Đổi tài khoản rồi Back và F5 không mở hay đọc tin nhắn của chủ cũ | Đạt · 2.7s | Đạt · 2.9s |
| 48 | [user · 690](../../../../../client/tests/user.spec.ts#L690) | Thử lại lịch sử vẫn giữ hội thoại vừa gửi, bản nháp và các mục đã hiện | Đạt · 2.7s | Đạt · 2.4s |
| 49 | [user · 716](../../../../../client/tests/user.spec.ts#L716) | Tìm tiêu đề nhiều khoảng trắng và xuống dòng nhất quán trước và sau F5 | Đạt · 2.3s | Đạt · 2.0s |
| 50 | [user · 737](../../../../../client/tests/user.spec.ts#L737) | Ngày mới giữ đúng phiên bản khi Back từ văn bản sửa đổi và F5 | Đạt · 2.3s | Đạt · 1.6s |
| 51 | [user · 772](../../../../../client/tests/user.spec.ts#L772) | Ngày ngoài phạm vi hoặc nhập dở không cho kết luận, ngày nhuận hợp lệ giữ focus | Đạt · 1.9s | Đạt · 1.5s |
| 52 | [user · 809](../../../../../client/tests/user.spec.ts#L809) | Back hai lần và Forward mở đúng hội thoại đã chọn, kể cả khi F5 | Đạt · 3.5s | Đạt · 3.2s |
| 53 | [user · 861](../../../../../client/tests/user.spec.ts#L861) | Hội thoại mới không xóa lỗi tải danh sách, thử lại khôi phục cả hai hội thoại | Đạt · 2.8s | Đạt · 2.4s |
| 54 | [user · 883](../../../../../client/tests/user.spec.ts#L883) | Lịch sử lọc tiêu đề cục bộ, mở đúng hội thoại của mình cả sau tải lại | Đạt · 4.1s | Đạt · 3.8s |
| 55 | [user · 936](../../../../../client/tests/user.spec.ts#L936) | Lỗi tải lịch sử không thành danh sách rỗng, thử lại chỉ đọc | Đạt · 2.5s | Đạt · 1.8s |
| 56 | [user · 953](../../../../../client/tests/user.spec.ts#L953) | Đổi tên, xuất và xóa dùng hội thoại mẫu tách khỏi lịch sử | Đạt · 2.8s | Đạt · 2.5s |
| 57 | [user · 978](../../../../../client/tests/user.spec.ts#L978) | Tra cứu chỉ lọc văn bản đã phát hành theo ngày và bốn trường, không gọi API | Đạt · 2.1s | Đạt · 1.9s |
| 58 | [user · 1024](../../../../../client/tests/user.spec.ts#L1024) | Tra cứu phân biệt lỗi nguồn với danh sách trống và không lộ bản đang rà soát | Đạt · 2.0s | Đạt · 1.7s |
| 59 | [user · 1049](../../../../../client/tests/user.spec.ts#L1049) | Chi tiết điều khoản đổi phiên bản đúng ngày, mở văn bản sửa đổi và quay lại giữ bộ lọc | Đạt · 2.3s | Đạt · 1.9s |
| 60 | [user · 1093](../../../../../client/tests/user.spec.ts#L1093) | Văn bản thiếu tệp gốc không tạo liên kết tải và nêu rõ mốc hết hiệu lực | Đạt · 2.2s | Đạt · 1.9s |
| 61 | [user · 1111](../../../../../client/tests/user.spec.ts#L1111) | Trích dẫn mẫu tách khỏi câu trả lời thật và luôn mở phiên bản đã trích | Đạt · 2.3s | Đạt · 2.2s |
| 62 | [user · 1149](../../../../../client/tests/user.spec.ts#L1149) | Hồ sơ thật tách khỏi thông tin công tác và bộ nhớ mẫu, không lưu lựa chọn | Đạt · 2.4s | Đạt · 2.3s |
| 63 | [user · 1201](../../../../../client/tests/user.spec.ts#L1201) | Không kết luận hiệu lực từ ngày xét không tồn tại trong đường dẫn | Đạt · 1.9s | Đạt · 1.7s |
| 64 | [user · 1211](../../../../../client/tests/user.spec.ts#L1211) | Các màn hình dùng chung giữ đúng vai trò và vừa khung ở màn hình hẹp | Đạt · 4.5s | Đạt · 3.3s |
| 65 | [user · 1247](../../../../../client/tests/user.spec.ts#L1247) | Lịch sử cập nhật thời điểm khi gửi thêm một câu trong hội thoại cũ | Đạt · 1.9s | Đạt · 1.9s |
| 66 | [user · 1260](../../../../../client/tests/user.spec.ts#L1260) | Review52 E7 thiếu câu hỏi trong cửa sổ GET không cho báo sai | Đạt · 2.5s | Đạt · 2.2s |
| 67 | [user · 1276](../../../../../client/tests/user.spec.ts#L1276) | Layout52 J1 J2 xem thử tình huống độc lập với hội thoại thật | Đạt · 2.7s | Đạt · 2.5s |
| 68 | [user · 1305](../../../../../client/tests/user.spec.ts#L1305) | Review52 chuyển về A ngay trong khi 201 chưa về | Đạt · 2.0s | Đạt · 1.8s |
| 69 | [user · 1323](../../../../../client/tests/user.spec.ts#L1323) | Review52 E5 bộ lọc riêng tư | Đạt · 2.1s | Đạt · 1.7s |
| 70 | [user · 1333](../../../../../client/tests/user.spec.ts#L1333) | Layout52 J5 lựa chọn và kết quả tìm lại chỉ xem trước | Đạt · 2.1s | Đạt · 1.9s |
| 71 | [user · 1356](../../../../../client/tests/user.spec.ts#L1356) | Review52 E1 E2 201 sau hai tuyến, F5 false | Đạt · 2.3s | Đạt · 2.0s |
| 72 | [user · 1356](../../../../../client/tests/user.spec.ts#L1356) | Review52 E1 E2 201 sau hai tuyến, F5 true | Đạt · 2.4s | Đạt · 1.8s |
| 73 | [user · 1386](../../../../../client/tests/user.spec.ts#L1386) | Race52 E4 Back trước 201, mất 202 và danh sách, Forward chỉ đọc B | Đạt · 2.3s | Đạt · 1.6s |
| 74 | [user · 1414](../../../../../client/tests/user.spec.ts#L1414) | Race52 F5 khi chờ 201 không phát lại POST | Đạt · 2.0s | Đạt · 1.8s |
| 75 | [user · 1414](../../../../../client/tests/user.spec.ts#L1414) | Race52 F5 khi chờ 202 không phát lại POST | Đạt · 2.0s | Đạt · 1.9s |
| 76 | [user · 1414](../../../../../client/tests/user.spec.ts#L1414) | Race52 F5 khi chờ SSE không phát lại POST | Đạt · 2.1s | Đạt · 1.5s |
| 77 | [user · 1447](../../../../../client/tests/user.spec.ts#L1447) | Race52 GET A muộn không thay B khi đổi liên tiếp | Đạt · 2.4s | Đạt · 2.1s |
| 78 | [user · 1471](../../../../../client/tests/user.spec.ts#L1471) | Guard52 mất 201 không cho gửi trùng | Đạt · 1.9s | Đạt · 1.7s |
| 79 | [user · 1490](../../../../../client/tests/user.spec.ts#L1490) | Guard52 E3 E6 thu hồi phiên từ tab khác khi chờ 201 | Đạt · 2.4s | Đạt · 2.2s |
| 80 | [user · 1490](../../../../../client/tests/user.spec.ts#L1490) | Guard52 E3 E6 thu hồi phiên từ tab khác khi chờ SSE | Đạt · 2.8s | Đạt · 2.5s |
| 81 | [user · 1525](../../../../../client/tests/user.spec.ts#L1525) | Review52 E7 không ghép cặp question | Đạt · 1.8s | Đạt · 2.0s |
| 82 | [user · 1525](../../../../../client/tests/user.spec.ts#L1525) | Review52 E7 không ghép cặp different-run | Đạt · 1.8s | Đạt · 1.6s |
| 83 | [user · 1525](../../../../../client/tests/user.spec.ts#L1525) | Review52 E7 không ghép cặp ambiguous-run | Đạt · 1.7s | Đạt · 1.9s |
| 84 | [user · 1544](../../../../../client/tests/user.spec.ts#L1544) | Privacy52 E3 E5 E6 không phục hồi năm trường sau đăng xuất, Back, đăng nhập và F5 | Đạt · 3.4s | Đạt · 3.1s |
| 85 | [user · 1582](../../../../../client/tests/user.spec.ts#L1582) | Revisit52 Back A rồi Forward B trước khi 201 về vẫn tiếp tục đúng B | Đạt · 2.2s | Đạt · 2.0s |
| 86 | [user · 1599](../../../../../client/tests/user.spec.ts#L1599) | Switch52 E3 Back đến mục chưa xác minh không hiện hội thoại đang xem thay thế | Đạt · 3.0s | Đạt · 2.9s |
| 87 | [user · 1621](../../../../../client/tests/user.spec.ts#L1621) | Switch52 E6 đăng xuất thật khi luồng SSE còn chờ dữ liệu | Đạt · 2.9s | Đạt · 2.7s |
| 88 | [user · 1656](../../../../../client/tests/user.spec.ts#L1656) | Switch52 E5 không áp dụng số hiệu và ngày xét cũ từ đường dẫn | Đạt · 1.4s | Đạt · 1.8s |
| 89 | [user · 1668](../../../../../client/tests/user.spec.ts#L1668) | Scope52 E4 không dùng lại khóa tin B khi chủ động hỏi cùng nội dung ở A | Đạt · 2.0s | Đạt · 2.2s |

## Ảnh kiểm tra trên mã cuối

- [axe-false](axe-false.png) · 1440 × 900
- [axe-true](axe-true.png) · 1440 × 900
- [chat-offline](chat-offline.png) · 1280 × 720
- [doubleAccept-docs](doubleAccept-docs.png) · 1440 × 900
- [doubleAccept-e1](doubleAccept-e1.png) · 1440 × 900
- [doubleAccept-known](doubleAccept-known.png) · 1440 × 900
- [doubleAccept-version](doubleAccept-version.png) · 1440 × 900
- [empty-b](empty-b.png) · 1440 × 900
- [failclosed-e1](failclosed-e1.png) · 1440 × 900
- [feedback-1024](feedback-1024.png) · 1024 × 900
- [feedback-1440](feedback-1440.png) · 1440 × 900
- [feedback-320](feedback-320.png) · 320 × 720
- [feedback-390](feedback-390.png) · 390 × 720
- [feedback-768](feedback-768.png) · 768 × 900
- [feedback-820](feedback-820.png) · 820 × 900
- [feedback](feedback.png) · 1440 × 900
- [keyAccept-e1](keyAccept-e1.png) · 1440 × 900
- [keyAccept-known](keyAccept-known.png) · 1440 × 900
- [logout-e6](logout-e6.png) · 1440 × 900
- [production-e4](production-e4.png) · 1440 × 900
- [review52-e4](review52-e4.png) · 1440 × 900
- [review52-e5](review52-e5.png) · 1440 × 900
- [review52-e7](review52-e7.png) · 1440 × 900
- [review52-j1-1024](review52-j1-1024.png) · 1024 × 900
- [review52-j1-1440](review52-j1-1440.png) · 1440 × 900
- [review52-j1-320](review52-j1-320.png) · 320 × 900
- [review52-j1-390](review52-j1-390.png) · 390 × 900
- [review52-j1-768](review52-j1-768.png) · 768 × 900
- [review52-j1-820](review52-j1-820.png) · 820 × 900
- [scenario-abstain](scenario-abstain.png) · 1440 × 900
- [scenario-answered](scenario-answered.png) · 1440 × 900
- [scenario-clarify](scenario-clarify.png) · 1440 × 900
- [scenario-conflict](scenario-conflict.png) · 1440 × 900
- [scenario-expired](scenario-expired.png) · 1440 × 900
- [scenario-offline](scenario-offline.png) · 1440 × 900
- [scenario-overload](scenario-overload.png) · 1440 × 900
- [scenario-partial](scenario-partial.png) · 1440 × 900
- [scenario-procedure](scenario-procedure.png) · 1440 × 900
- [scenario-stopped](scenario-stopped.png) · 1440 × 900
- [scenario-unavailable](scenario-unavailable.png) · 1440 × 900
- [scenario-waiting](scenario-waiting.png) · 1440 × 900
- [switch-e3](switch-e3.png) · 1440 × 900
- [user-chat-progress](user-chat-progress.png) · 1440 × 900
- [user-citation](user-citation.png) · 1440 × 900
- [user-detail](user-detail.png) · 1440 × 900
- [user-documents](user-documents.png) · 1440 × 900
- [user-feedback](user-feedback.png) · 1440 × 900
- [user-history](user-history.png) · 1440 × 900
- [user-settings](user-settings.png) · 1440 × 900
- [user-source-missing](user-source-missing.png) · 1440 × 900
- [window200](window200.png) · 1440 × 900
