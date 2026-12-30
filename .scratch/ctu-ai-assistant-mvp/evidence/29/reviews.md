# Ticket 29 · Review độc lập

Đối chiếu nhánh làm việc với c86b26e. Hai hướng độc lập kiểm mã, yêu cầu và test. Bảng gộp các lỗi cùng nguyên nhân do cả hai phát hiện. P1 có nguy cơ gửi trùng, sai phiên hoặc mất khả năng sử dụng. P2 ảnh hưởng phục hồi ở tổ hợp cụ thể. P3 là nhận định về khả năng bảo trì.

## Lát triển khai và vòng đầu

| Mức và nguồn | Vị trí | Tái hiện và nguyên nhân | Tác động và sửa | Kiểm lại |
|---|---|---|---|---|
| P1 · Backend | backend/identity.py, login | Cookie cũ đang xoay khi đăng nhập thay thế. Xóa theo hash sau khi đợi khóa hàng | Phiên trước còn dùng được. Lấy mã phiên trước khi chờ, thu hồi đúng dòng theo UUID | test_logout_while_refresh_rotates_revokes_same_login, cả đăng xuất và đăng nhập thay thế |
| P1 · Client | Chat.tsx, sessionVault.ts | Mở sẵn B, A mất 202, B gửi cùng nội dung. Cache đã nạp trước khi A ghi | Có thể cấp hai khóa. Đọc và hợp nhất theo đích trước khi chuẩn bị POST, giữ khóa chờ trong RAM | session29, thẻ mở trước, có và không F5 |
| P1 · Client | SessionVault.pending | Làm hỏng một trong hai bản mã. Lỗi giải mã dừng cả nhóm | Bỏ sót GET còn thực hiện được. Duyệt và báo hỏng riêng từng mục | session29, một biên nhận hỏng |
| P1 · Standards | Chat.confirm và SessionVault.retire | A mất 202, B dùng lại khóa rồi xác nhận, A F5. Xóa trước khi tất cả thẻ gửi nhận kết quả | A mất đối soát. Giữ tham chiếu từng mục, chỉ dọn sau khi các thẻ gửi xác nhận | session29, hai biến thể thẻ mở trước |
| P1 · Spec, P2 · Standards | Chat.open | Đích ngoài 100 mục gần nhất, mất 202 và F5. Chỉ tìm trong danh sách | Không mở được đúng hội thoại. Ưu tiên ánh xạ cùng phiên cho giao dịch chờ, dùng lại khi ngoài trang | session29, đích ngoài 100 |
| P1 · Spec | Chat.prepareSend | Xóa kho sau khi mất 202, F5, bấm Gửi. Nhầm thiếu biên nhận với chưa gửi | Có thể tạo run trùng. Giữ dấu chờ khi chưa chứng minh được kết quả, cho đọc lịch sử | session29, thiếu biên nhận sau F5 |
| P2 · Standards | Chat.recoverPending | Lần đầu thiếu khóa, sau đó lấy được và GET recorded. Dấu chờ không gắn lại với mục đang mở | Cảnh báo sai sau GET. Theo dõi dấu theo giao dịch và dọn đúng mục khi xác nhận | session29, thiếu khóa tạm thời |
| P2 · Cả hai | session.observeAccess | pageshow gặp 429 hoặc lỗi mạng, bỏ qua lỗi kiểm hồ sơ | Giữ giao diện chưa xác minh. Ẩn hồ sơ và thử lại với phiên dự kiến | session29, kiểm lại 429 |
| P2 · Spec | Chat.submit | Rời trang ngay lúc chờ khóa tạo, mất 201, F5 và Back. Đặt tham chiếu sau await | Mất đích đối soát. Gắn tham chiếu trước khi đợi, hoàn tác khi ghi lỗi | session29, rời trang chờ khóa tạo |
| P2 · Hồi quy nền | AppShell và Chat.select | ADMIN chuyển chế độ USER rồi F5. Chat thay history.state trước hiệu ứng khôi phục | Mất chế độ hiển thị. Giữ viewAsUser ngay khi thay mục lịch sử | admin.spec và accounts29 |
| P2 · Form | Accounts.tsx | Tải lại sau xung đột có thể gửi lại form | Sai thao tác. Nút tải lại dùng button riêng và chỉ tải danh sách | accounts29, xung đột sau cập nhật hồ sơ |
| P3 · Standards | ai.public, ai.runtime, accounts.py, Accounts.tsx, user.spec, test_conversations | Đọc đường gọi cho thấy định dạng lời chào ở biên kiểu, chọn audit lặp, rẽ nhánh theo nhãn, lặp thiết lập kho lỗi và SQL cấp phiên | Khó thay đổi, dễ lệch hành vi. Chuyển định dạng vào runtime, dùng action trên payload, mã thao tác và boolean khóa, helper reloadWithoutKey và issue_sessions | Reviewer kiểm lại từng vị trí, lint, mypy, test API và trình duyệt |

## Các vòng kiểm lại

| Mức và nguồn | Vị trí | Cách tái hiện và nguyên nhân | Tác động và sửa | Kiểm lại |
|---|---|---|---|---|
| P1 · Cả hai | app/main.tsx, account/Settings.tsx | Giữ PATCH 200, pageshow gặp 429, nhả PATCH. Không tăng thế hệ khi xóa kho | Dựng shell với kho đã đóng, trắng trang. Tăng thế hệ và bỏ kết quả cũ | accounts29, thử tải lại sau PATCH muộn |
| P1 · Spec | Chat.recoverPending | Hai lượt mất 202, xóa riêng biên nhận đầu, F5. Có biên nhận khác che mất mục thiếu | Có thể gửi trùng. Đối chiếu từng dấu băm khóa ngẫu nhiên, GET phần còn nguyên, chặn khóa mới nếu thiếu | session29, mất riêng một biên nhận |
| P2 · Standards | Chat.open và select | IDB lỗi một lần khi mở hội thoại sạch. Coi lỗi đọc như bằng chứng đã POST | Chặn gửi sau khi kho phục hồi. Tách lỗi tạm khỏi dấu giao dịch | session29, đọc kho lỗi tạm thời |
| P2 · Standards | SessionVault.withReceipts | A đọc refs, B thêm ref, A xóa từ snapshot cũ | Mất khóa của B. Dùng chung Web Lock khi ghi và khi dọn, thả trước HTTP | Tái hiện bằng Node, Playwright kiểm phạm vi khóa và hai thẻ |
| P2 · Spec | Chat.open | Rời Chat khi chờ Web Lock, mất 202, danh sách lỗi lúc Back. Thiếu dấu chờ nên trả về sớm | Không GET được. Dùng ánh xạ đúng phiên và kiểm biên nhận trước khi vượt lỗi danh sách. Giữ hành vi 52 khi không có biên nhận | session29, rời trang chờ gửi và hai ca lỗi danh sách user.spec |
| P2 · Cả hai | Chat.confirm, SessionVault.removeReference | 202 thành công đến sau khi rời Chat hoặc B chỉ đọc lúc A chờ. Xóa bản mã khi mục lịch sử còn dấu | F5 và Back chặn gửi. Giữ cờ xác nhận mã hóa cho mục ẩn và chỉ gắn dấu cho bên gửi | Hai ca nhận 202 rồi F5, gửi thành công câu tiếp |

Hai reviewer kiểm lại P2 cuối cùng, không thấy lỗi còn trong hai biến thể. Standards dùng thêm mô phỏng Node với các hàm TS và kho giả lập. Spec kiểm luồng và thứ tự test. Kết quả Chromium, HTTP, SSE và PostgreSQL do lượt kiểm tích hợp chạy riêng, xem [ma trận](README.md). Không coi review tĩnh là bằng chứng chạy trình duyệt.

## Vòng hồi quy 52 sau tích hợp

| Mức và nguồn | Vị trí | Tái hiện và nguyên nhân | Ảnh hưởng và sửa | Kết quả |
|---|---|---|---|---|
| P2 · Chromium | Documents.tsx, returnToResults | Quay lại kết quả và F5 ngay. Bản sao bộ lọc chưa kịp ghi. Tái hiện bằng cách làm put ném lỗi quota sau khi mở chi tiết | Không hiển thị được bộ lọc dù bản mã chi tiết còn đủ năm trường. Dùng lại tham chiếu đã lưu, tách date và detailDate | Trước sửa trượt ngày xét, sau sửa 12/12 qua ba lượt |
| P2 · Standards | Documents.tsx, editing | Từ chi tiết chọn menu Tra cứu văn bản rồi sửa từ khóa. pushState không phát popstate. Back rồi quay lại kết quả cho từ khóa mới | Ghi đè mục lịch sử. Kết thúc lượt sửa khi hash hoặc trạng thái hiển thị đổi. Chỉnh lần tiếp theo có tham chiếu mới | Chromium trượt đúng từ khóa trước sửa. Sau sửa 5 ca × 2 lượt đạt 10/10 |

Standards và Spec kiểm lại cả hai bản sửa. Standards xác minh thêm bằng Node cho nút quay lại, menu và visibilitychange. Không coi mô phỏng là kiểm thử riêng thao tác nhân đôi tab của trình duyệt.

## Kiểm lưu lượng 53 và 54

P2 kiểm thử tại legal.spec.ts và admin.spec.ts. Khi bật chặn tải mô-đun ngay sau khi bấm đồng ý, kiểm lưu lượng cuối ca có lúc thiếu POST đồng ý dù đã vào được vùng làm việc. Đổi từ danh sách request cuối ca sang listener chung vẫn tái hiện ở ADMIN. Đã đăng ký chặn đúng tài nguyên trước đăng nhập ở cả hai ca. Không phụ thuộc thời điểm bật chặn lúc POST đang chạy. Giữ nguyên yêu cầu một POST đăng nhập và một POST đồng ý, kiểm số lần refresh và nhận khóa. Hai ca chạy năm lượt đạt 10/10. Standards kiểm lại helper chung, gồm cả từ chối POST lạ và lỗi trang.

## Review độc lập trước khi phát hành nhánh

Hai reviewer đọc lại trực tiếp thay đổi từ c86b26e, tài liệu, ADR, tracker và kiểm thử. Các mức dưới đây áp dụng cho lỗi trước khi sửa. Các lệnh kiểm thử chạy trong worktree riêng. Không đưa log lỗi, nội dung request hay bí mật vào báo cáo.

| Mức và hướng | Vị trí | Tái hiện và nguyên nhân | Tác động và sửa | Kiểm hồi quy |
|---|---|---|---|---|
| Major · Standards | backend/accounts.py, update_user | Giữ đăng nhập chuyển ADMIN sang U sau khi khóa U, đồng thời PATCH U chờ với phiên ADMIN bị khóa | Deadlock, HTTP 500. Khóa đích trước, kiểm lại phiên và vai trò actor dưới khóa, từ chối phiên cũ | test_switch_from_admin_while_patch_waits_for_target |
| P2 · Cả hai | accounts.admin_profile | Gọi PATCH bằng tài khoản thiếu quyền. Ngoại lệ 403 rollback hạn mức | Thiếu lần tính quota. Commit hạn mức trước kiểm quyền, tách giao dịch nghiệp vụ | test_forbidden_admin_patch_counts_towards_account_limit |
| P2 · Standards | accounts.preferences | Trigger thử làm hết hạn access token sau UPDATE, trước đọc lại | Assert gây 500. Trả 401 và rollback hồ sơ cùng audit thành công | test_expiry_during_profile_update_rolls_back |
| P2 · Standards | Settings.tsx và Accounts.tsx | Giữ phản hồi ghi rồi sửa form. Phản hồi cũ thay giá trị mới | Khóa tương tác khi đang lưu, kiểm lại cờ khi submit | accounts29, PATCH muộn và trạng thái inert |
| Major · Spec | app/main.tsx | F5 sau mất 201 hoặc 202, refresh lần đầu bị lỗi mạng hoặc 429. Chuyển sang màn đăng nhập xóa tham chiếu | Mất đường đối soát. Ẩn dữ liệu, xác minh lại rồi GET đúng khóa, không POST thêm | session29, hai ca F5 lỗi refresh tạm thời |
| Major · Spec | Chat.savedPending | Back sau đăng nhập lại cùng chủ. Dấu chờ lịch sử chưa gắn phiên | Câu mới bị chặn. Chỉ nhập dấu chờ của đúng phiên | session29, dấu chờ phiên cũ |
| Major · Spec | SessionVault.prepare và pending | Rời Chat khi chờ Web Lock, mất 202, xóa riêng biên nhận, F5 và Back | Có thể gửi trùng. Ghi cờ mã hóa cùng giao dịch, nhận ra mất riêng một mục và vẫn đọc lịch sử | session29, rời trang lúc chờ khóa gửi |
| Major · Standards | sessionVault.transaction | Lệnh put thứ hai ném lỗi đồng bộ, lệnh đầu đã xếp hàng | Cờ mồ côi chặn gửi thủ công. Hủy transaction khi callback ném lỗi | session29, kho lỗi sau 201, đúng một lần tạo và một lần gửi |
| P2 · Spec | transport/chat.ts | Giữ GET đối soát thử lại sau 401, yêu cầu đăng xuất từ tab khác | Giữ Web Lock vô hạn. Giới hạn chờ 10 giây cho retry và bắt tay SSE | session29, GET đối soát thử lại sau 401 |
| Major · Spec | Chat.open | A đang gửi, mở B mất 202 từ tab khác. Điều kiện bỏ đọc kho áp dụng cho mọi đích | Có thể theo dõi hoặc dừng sai lượt. Chỉ bỏ qua thao tác cùng đích | session29, mở hội thoại có 202 chưa rõ ở tab khác |
| Major · Cả hai | transport/session.ts | Rời trang hồ sơ khi refresh đang chờ rồi trả 401 hoặc 429. Màn hình đã tháo bỏ qua lỗi | Shell và khóa cũ còn trong bộ nhớ. Xử lý theo thế hệ phiên tại transport | accounts29, rời hồ sơ trước khi refresh trả 401 và 429 |
| Major · Cả hai | pyproject.toml, tests/api, client/tests/browser.ts và các spec gọi HTTP | Làm assertion hoặc request thử thất bại. Traceback chứa đối số, biểu thức và log. Playwright đưa giá trị fill và header HTTP vào lỗi | Nguy cơ lộ thông tin đăng nhập. Rút gọn traceback, bỏ mở rộng assertion và log capture, bỏ body khỏi thông báo lỗi. Dùng setter gốc trên trường mật khẩu đang focus, thay lỗi mạng tại nguồn, chỉ so sánh khóa bằng boolean và tắt snapshot chẩn đoán trang | tests/ci/test_diagnostics.py và hai ca lỗi Chromium cô lập bên dưới |
| P2 · Spec | identity.spec.ts | Nếu HttpOnly hồi quy, assertion có thể in cookie | Kiểm độ dài bằng 0, vẫn kiểm riêng HttpOnly, Secure và SameSite | identity.spec.ts |

### Thử chẩn đoán lỗi có kiểm soát

- Pytest con cố ý thất bại với chuỗi ngẫu nhiên trong assertion, stdout và log. Trước sửa tìm thấy chuỗi. Sau sửa tiến trình con vẫn thất bại đúng AssertionError, không lộ chuỗi. Kiểm tự động trong bộ Pytest.
- Chromium chạy hai tiến trình thử riêng với chuỗi ngẫu nhiên không phải thông tin đăng nhập. Một ca nhập vào trường mật khẩu bị vô hiệu hóa. Một ca POST tới cổng loopback đóng với header thử. Trước sửa tìm thấy chuỗi ở đầu ra và artifact của cả hai ca. Sau sửa cả hai vẫn thất bại đúng đường lỗi, không tìm thấy chuỗi trong stdout, stderr hoặc các tệp đầu ra. Không lưu bản chụp của phép thử lỗi.
- Kết luận giới hạn ở cấu hình kiểm thử mặc định của repo. Không bật trace, quay video, debug giao thức hay thu thập payload. Ảnh nghiệm thu chỉ chụp dữ liệu thử sau khi đóng form mật khẩu.

Minor · Spec tại ADR-0006. Khi chưa có khóa giải mã, bước chuẩn bị có thể đợi API cấp khóa. Câu cũ mô tả rộng hơn hành vi thật. Đã chỉ rõ Web Lock theo đích được thả trước POST Chat, đối chiếu với prepareSend và SessionVault.current.

### Kết luận kiểm lại

Standards kiểm 67 tệp, gồm ảnh, cấu hình và kiểm thử. Spec đối chiếu 4 tiêu chí, 4 bàn giao và A1–E1. Hai hướng kiểm lại mã và các ca hồi quy, không thấy phát hiện chặn còn mở. Kiểm động chạy riêng trên đúng mã đã review. Các ca ở bảng trên đạt trong Pytest 124/124, Chromium preview 221/221 và production 22/22. Xem [ma trận và giới hạn](README.md).
