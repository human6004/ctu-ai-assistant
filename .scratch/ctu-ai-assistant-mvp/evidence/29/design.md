# Ticket 29 · Thiết kế được duyệt

**Tác giả đã duyệt A1, B1, C1, D1, E1.** Mốc `origin/master` là `c86b26e` (Ticket 05), nhánh `codex/29-account-session`. 01 đã done. Giữ bốn tiêu chí gốc và checklist [bàn giao 04](../../issues/29-cap-va-quan-ly-tai-khoan.md#comments). Không thay nhãn quyết định gốc, DAG hay ownership.

## 1. Nền hiện tại và điểm cần sửa

| Phần | Có sẵn và tái sử dụng | Phần 29 bổ sung |
|---|---|---|
| 01 | Bootstrap ADMIN, Argon2id, đồng ý, GET /me, đổi mật khẩu, đăng xuất, hạn mức, CSRF, audit, cookie, Web Locks và BroadcastChannel | Tách lần đăng nhập khỏi token, kiểm khóa tài khoản, quản lý vai trò, hồ sơ, cấp lại khóa, kiểm phản hồi muộn |
| 02 và 04 | Hội thoại theo chủ, hai POST độc lập, GET đối soát, SSE, Dừng. Kiểu UserContext đã có user_id, org_id và position | Điền ngữ cảnh từ DB. Giữ liên kết giao dịch trước POST, khôi phục sau F5, chặn phản hồi và luồng cũ |
| 51, 52 và 55 | Điều hướng theo vai trò và kênh, chế độ USER, Account, SettingsPreview, Documents, SessionViews | Nối hồ sơ thật, bộ cấp khóa và IndexedDB, phục hồi bộ lọc và màn hình theo mục lịch sử |
| 54 | Accounts đang nhập dữ liệu mẫu trực tiếp, thử lọc vai trò và trạng thái, kiểm form, xem trước đổi vai, khóa và mở khóa | Tái dùng bố cục và điều khiển. Tách nguồn mẫu khỏi production, thêm truy vấn, xác nhận và kết quả thật |
| 05 | CI kiểm import và vòng phụ thuộc, OpenAPI, typecheck, test, image và audit | Giữ mọi kiểm tra. Thêm ca sai quyền, chuyển phiên, nâng cấp và dò rò rỉ |

Trước thay đổi

```text
Web → transport SDK → Caddy → FastAPI identity → users + sessions + audit
                                     conversations → ai.public.UserContext(user_id)
Web → AppShell theo user.id → SessionViews trong RAM, chưa có provider/store
                            → Accounts, SettingsPreview, Documents dùng mẫu
```

Sau tích hợp

```text
Web / giao diện Mobile → AppShell theo chủ + lần đăng nhập
    ├─ account, admin Web → transport → SDK OpenAPI → Caddy HTTPS
    ├─ chat → POST 201 / 202, GET đối soát, REST/SSE → Caddy HTTPS
    └─ SessionViews → SessionKeyProvider (RAM) → transport → Caddy HTTPS
                    → EncryptedSessionStore → IndexedDB (bản mã)
Caddy → FastAPI
    ├─ identity → PostgreSQL users, đơn vị tài khoản, sessions, audit
    │           → bí mật gốc riêng của API → khóa đúng phiên
    └─ conversations → kiểm phiên, đồng ý và chủ sở hữu → PostgreSQL
                     → ai.public.UserContext(user_id, account_unit_id, position, form_of_address, org_id=None)
```

API là nơi lắp runtime. Backend chỉ gọi ai.public. Không thêm dịch vụ, thư viện mật mã hoặc kết nối AI. Giữ quyền và ownership của [18](../../issues/18-doi-tuong-va-xung-dot.md), [36](../../issues/36-co-cau-va-dau-moi.md), [47](../../issues/47-kiem-tra-quyen-va-an-toan.md). Không dựng dữ liệu pháp lý, APK hay API tra cứu văn bản của 32.

## 2. Năm quyết định của tác giả

Tác giả chọn phương án đầu trong mỗi mục. Các phương án khác được giữ để đối chiếu.

**A. Quản lý ADMIN và trường được phép sửa.** C-03 đã chốt ADMIN đầu tiên lúc cài và chỉ cấp mới USER, LEGAL_OFFICER. Đã chọn cho xem danh sách cả ba vai trò, chỉ cho đổi USER ↔ LEGAL_OFFICER, khóa, mở khóa và sửa đơn vị, chức danh của hai nhóm này. Chặn nâng thành ADMIN, chặn thao tác quản trị lên ADMIN, kể cả chính mình. Mọi ADMIN vẫn tự sửa hồ sơ cá nhân như các chủ tài khoản khác. Không có đường tự khóa, tự đổi quyền hoặc loại ADMIN cuối. Đổi lại, chưa ủy quyền quản trị qua Web. Phương án rộng hơn cho đổi quyền hoặc khóa ADMIN khác cần bảo vệ ADMIN hoạt động cuối dưới thao tác đồng thời và mở thêm đường cấp đặc quyền. Email định danh giữ cố định sau cấp. Chỉ chủ tài khoản đổi mật khẩu và xưng hô. Không thêm reset hộ hoặc ép đổi lần đầu.

**B. Thu hồi khi đổi quyền.** Đã chọn thu hồi mọi phiên của người bị đổi vai trò hoặc bị khóa trong cùng giao dịch. Mở khóa cần đăng nhập mới. Cách này ngăn phiên cũ nhận cả quyền mới khi nâng vai trò nhưng làm gián đoạn công việc chưa lưu. Phương án giữ phiên khi đổi vai trò giảm gián đoạn, phải đồng bộ lại quyền đang dùng và cho phiên cũ nhận quyền mới. Chỉnh hồ sơ thông thường giữ phiên. Đăng xuất chỉ thu hồi phiên tương ứng. Đổi mật khẩu vẫn thu hồi tất cả theo 01.

**C. Đơn vị khi chưa có bản chiếu tổ chức.** Đã chọn ADMIN chọn hoặc thêm tên đơn vị chỉ dùng cho tài khoản ngay khi cấp hoặc sửa. Chủ hồ sơ chọn đơn vị đã có. Máy chủ sinh mã riêng, kiểm trùng tên chuẩn hóa, đánh dấu chỉ dùng cho tài khoản. Có thể dùng ngay trên DB trống, cần quản lý trùng tên. Phương án danh mục nạp sẵn đơn giản hơn nhưng không có nguồn production đã duyệt và không thể cấp đủ trường trên DB trống. Chỉ test mới nạp mẫu. Không mở quản lý cây, liên hệ, lịch sử, suy luận pháp lý hay tự ánh xạ sang mã chính thức. Dùng org_id thật khi có nguồn đã xác minh. Với đơn vị chỉ dùng cho tài khoản, truyền mã có phạm vi riêng và dấu phân biệt trong kiểu UserContext. Không coi đó là org_id pháp lý.

**D. Giao thức khóa và phục hồi.** Theo [ownership §7.6](../../reviews/ticket-ownership-audit.md#phien-29), D3 đã chốt phạm vi và quyền cấp lại. Đã chọn [HKDF-SHA-256](https://www.rfc-editor.org/rfc/rfc5869.html#section-3.2) từ bí mật ngẫu nhiên 32 byte riêng của API, với ngữ cảnh gồm nhãn mục đích, phiên bản, định danh chủ và UUID phiên. Cấp bằng GET /me/session-key sau xác thực. Web dùng [AES-256-GCM](https://developer.mozilla.org/en-US/docs/Web/API/AesGcmParams). Không lưu khóa phiên trong DB. Mất hoặc thay bí mật gốc làm mất khả năng mở bản mã cục bộ trước đó. Lộ bí mật gốc và định danh làm tăng phạm vi ảnh hưởng. Phương án khác tạo khóa ngẫu nhiên từng phiên, bọc bằng khóa máy chủ và lưu bản bọc trong DB. Dễ hủy riêng vật liệu khóa hơn, thêm cột, xử lý phiên cũ và xoay khóa bọc.

[README tracker dòng 74](../../README.md#L74) nói 52 chỉ giữ khóa chống trùng trong RAM. [Checklist 29](../../issues/29-cap-va-quan-ly-tai-khoan.md#comments) yêu cầu khôi phục chúng qua F5. Đã chọn ghi rõ chỉ **bản rõ** ở RAM. Cho phép lưu bản mã tối thiểu phục vụ đối soát. Nếu cấm cả bản mã, F5 không thể khôi phục khóa ngẫu nhiên cũ với hợp đồng 04 hiện có. Giữ nguyên [API 04](../../../../docs/API_DESIGN.md#42-vòng-đời-một-lượt-hỏi).

**E. Kho không ghi được trước khi gửi.** Đã chọn chặn riêng POST chưa gửi nếu không thể lưu bản mã cần thiết. Hiện lỗi, cho thử lưu lại và yêu cầu thao tác gửi rõ ràng. Vẫn cho đọc lịch sử từ server khi đủ quyền. Nếu đã nhận 201 thì giữ hội thoại vừa tạo và báo câu đầu chưa gửi. Nếu kết quả POST chưa rõ, chỉ cho đọc lại để đối soát. Phương án cho xác nhận gửi với khóa chỉ trong RAM duy trì chat khi trình duyệt chặn kho, nhưng F5 có thể mất đường đối soát. Không có phương án nào lưu khóa dạng rõ ngoài RAM.

## 3. Danh tính và quyền

| Khái niệm | Phạm vi |
|---|---|
| Tài khoản | user_id bền vững, email duy nhất, mật khẩu băm, vai trò, trạng thái, đồng ý và hồ sơ |
| Phiên đăng nhập | login_session_id do server cấp mỗi lần đăng nhập, ổn định khi refresh, nhiều phiên cùng tài khoản có thể cùng tồn tại |
| Access token | Bearer ngắn hạn 10 phút trong RAM, server giữ băm, xoay làm token cũ hết hiệu lực |
| Refresh token | Cookie __Host-ctu HttpOnly, Secure, SameSite Strict, 7 ngày theo 01, chỉ dùng một lần, server giữ băm |
| Khóa mã hóa phiên | Chỉ bảo vệ trạng thái Web của lần đăng nhập đó. Tách khỏi message_key mã hóa tin nhắn trên server |
| Idempotency-Key | Riêng cho mỗi thao tác tạo hoặc gửi. Băm ở server theo vòng đời dữ liệu. Phạm vi chủ, thao tác và đích vẫn theo 04 |
| user_context | Backend tạo trong tiến trình từ phiên và hồ sơ DB. Thông tin tự khai chỉ là gợi ý. Không dùng email, token hay role để suy ra Subject |
| Vai trò ứng dụng | Quyền dùng chức năng. ADMIN ở chế độ USER chỉ thay đổi giao diện Web |
| Đối tượng áp dụng | Nhóm được quy định pháp lý nhắc đến. 18 sở hữu xét điều kiện. ADR-0002 giữ quyền tra mọi văn bản đã phát hành |

| Hành vi | USER | LEGAL_OFFICER | ADMIN |
|---|---|---|---|
| Đọc hồ sơ, đồng ý, sửa đơn vị, chức danh, xưng hô, đổi mật khẩu, đăng xuất | Của mình | Của mình | Của mình |
| Nhận khóa và đọc lại trạng thái sau xác thực, đồng ý | Đúng phiên | Đúng phiên | Đúng phiên |
| Chat, SSE, đối soát, Dừng sau đồng ý | Đúng chủ | Đúng chủ | Đúng chủ |
| Chức năng pháp chế trên Web theo ma trận hiện có | Không | Có | Có |
| Quản trị tài khoản trên Web và API | Không | Không | Có, theo A |
| Đọc hội thoại hoặc memory khác chủ, giả danh | Không | Không | Không |

Mobile chỉ có khu vực cá nhân. Kiểm quyền ở Backend độc lập menu. Không thay đổi yêu cầu đồng ý của API hồ sơ, đồng ý, mật khẩu và đăng xuất trong SECURITY §2. Khu vực làm việc, quản trị và khóa phục hồi chỉ mở sau đồng ý. Dữ liệu hồ sơ không có giới tính, không thêm thông tin cá nhân ngoài đặc tả.

## 4. Hợp đồng dự kiến và dữ liệu

Tiền tố `/api/v1`. Giữ sáu tuyến của 01 và toàn bộ tuyến 04. Dùng SDK sinh tự động. Không truyền khóa, token hay tham số tìm email qua URL. Tìm email trên toàn danh sách bằng truy vấn trong body. Lọc vai trò và trạng thái, phân trang cursor ổn định.

| Tuyến dự kiến | Hành vi |
|---|---|
| GET /me | Bổ sung login_session_id, đơn vị, chức danh, cách xưng hô, phiên bản hồ sơ. Không chứa khóa |
| PATCH /me/preferences | Chỉ ba trường tự sửa và phiên bản dự kiến. Dùng lựa chọn xưng hô của 52 |
| GET /me/units | Danh mục tối thiểu để chọn, có dấu chỉ dùng cho tài khoản |
| GET /me/session-key | Bearer, cookie khớp phiên hiện tại, đồng ý, no-store. Trả ID phiên và khóa 32 byte mã hóa Base64 qua HTTPS. Không nhận ID để chọn phiên |
| POST /admin/users/search | Danh sách và tìm email có lọc theo vai trò, trạng thái. Chỉ trả thông tin quản lý |
| POST /admin/users | Email, mật khẩu ban đầu 15–256 ký tự, vai trò, đơn vị, chức danh. Từ chối mật khẩu toàn khoảng trắng, email trùng và trường thừa |
| GET /admin/users/{id}, PATCH /admin/users/{id} | Chi tiết tối thiểu. Mỗi PATCH thực hiện một loại thay đổi có phiên bản đích, gồm công tác, vai trò hoặc trạng thái |

Giữ RFC 9457, request_id và Retry-After. 401 khi phiên vô hiệu, 403 thiếu quyền, 404 không có đích được phép xem, 409 xung đột hoặc trùng, 422 sai dữ liệu, 429 quá hạn mức. Dùng lược đồ tách riêng để ngăn gửi kèm quyền, thông tin chủ hay trường bí mật. Không trả hash, mật khẩu hay khóa trong DTO quản trị.

Migration `004_account_session.sql` kế tiếp 001–003. Giữ app.users và app.sessions. Thêm trạng thái khóa quản trị độc lập với khóa tạm do sai mật khẩu, phiên bản hàng, đơn vị, chức danh, xưng hô. Hồ sơ cũ có thể chưa khai đơn vị/chức danh. Bảng danh mục tài khoản tối thiểu có FK từ users. Thêm UUID phiên duy nhất, không rỗng, cấp một UUID độc lập cho từng dòng cũ, giữ hash và hạn dùng. Không sửa lịch sử, khóa tin nhắn hay bản băm chống trùng. Dùng bootstrap có advisory lock, một giao dịch, chạy lại không cấp lại UUID, không đặt lại mật khẩu. Chỉ cấp quyền SQL cần thiết. Kiểm index, unique email, FK, dữ liệu cũ và rollback.

Đọc lại trạng thái, vai trò và phiên trong giao dịch ghi, khóa hàng theo thứ tự nhất quán và kiểm phiên bản để ngăn ghi đè. Thu hồi và ghi audit thành công cùng giao dịch. Audit thất bại ghi riêng cả lỗi kiểm dữ liệu, CSRF và thiếu quyền. Chỉ ghi actor, target, action, result, thời gian, request_id. Không ghi email, nội dung hồ sơ, cookie hay khóa. Không thêm API tra audit của 38.

## 5. Vòng đời và tích hợp

1. Đăng nhập tạo UUID mới, thu hồi phiên tương ứng cookie cũ của trình duyệt theo 01. Refresh dùng giao dịch tiêu thụ một lần, thay cặp token nhưng giữ UUID. F5 tuần tự qua Web Locks, xác minh /me rồi mới lấy khóa. Không cho cookie đã tiêu thụ thêm thời gian sử dụng. Nếu mất Set-Cookie sau commit, 401 và đăng nhập lại theo [quyết định 01](../../issues/01-dang-nhap-web.md#refresh-f5).
2. Ràng buộc mọi kết quả với chủ, phiên, thế hệ yêu cầu và đích. Chặn retry sang phiên khác kể cả cùng user_id. Kiểm khi mở lại tab và khi kết nối lại. Dừng nhận SSE nếu phiên bị thu hồi, kiểm lại khi phát dữ liệu và heartbeat, không hủy run chỉ vì mất kết nối. BroadcastChannel chỉ phát tín hiệu. Không giữ khóa xoay cookie trong lúc chờ giao dịch chat thông thường.
3. Nhập khóa Web Crypto không cho xuất, chỉ giữ tham chiếu trong RAM. IV ngẫu nhiên 96 bit mới mỗi lần mã hóa. Dữ liệu xác thực ràng buộc máy chủ, phiên, loại mục, phiên bản và tham chiếu. IndexedDB chỉ lưu tham chiếu ngẫu nhiên, IV và bản mã có xác thực. Không lưu nguyên văn câu hỏi, trả lời, nháp, token hay khóa giải mã. Không dùng localStorage, sessionStorage hay history để lưu bí mật.
4. Ghi bền bản mã tối thiểu trước mỗi POST, tách từng giao dịch để các tab không ghi đè. Lưu khóa chống trùng, thao tác, đích đã biết, dấu đối chiếu nội dung nằm trong bản mã khi cần thử lại thủ công. Mất 201 hoặc 202 chỉ GET /requests/reconcile với header của 04. recorded khôi phục đúng ID, chưa gửi câu đầu thì báo rõ. unknown hoặc GET lỗi giữ cảnh báo và nút đọc lại. Không tự POST lại, suy từ tin cuối hay gắn Dừng khi thiếu run đã xác minh. Nếu chưa lưu được bản mã trước POST, xử lý theo E. Nếu lỗi sau khi gửi, giữ bằng chứng còn có trong RAM và chỉ đề nghị đọc lại, không tuyên bố phục hồi được qua F5.
5. Nối Documents với SessionViews ở luồng tra cứu mẫu của 52. Lưu riêng từ khóa, số hiệu, lĩnh vực, hiệu lực, ngày xét, văn bản đang mở và ngày tại chi tiết. Khôi phục sau xác thực, mỗi mục lịch sử và tab độc lập. Giữ lối đọc bản lưu đã xác minh từ danh sách cùng chủ theo user.spec.ts:816–845. Không dùng dấu băm lịch sử làm quyền khôi phục dữ liệu phiên cũ.
6. Khi đăng xuất, đổi chủ, mất hiệu lực hoặc đổi mật khẩu, vô hiệu hóa bộ nhớ, bỏ phản hồi muộn, dừng theo dõi, dọn bản mã đúng phạm vi, kiểm lại ở tab khác. Phiên chưa xác minh không hiển thị dữ liệu cũ. Khi lỗi kho, sai khóa, hỏng bản mã, mất mạng hoặc 429, báo giới hạn và cho thử lại an toàn. Không xóa nhầm phiên mới. Backend chặn cấp lại sau thu hồi. Tab offline có thể còn dữ liệu đã nhận. [Web Crypto](https://www.w3.org/TR/webcrypto/#security-considerations) không bảo đảm xóa vật lý khóa khi bỏ tham chiếu. Mã hóa không chống được XSS đang hoạt động.
7. Giữ preview có nhãn, form mẫu không ghi dữ liệu thật. Production tái dùng bố cục 54 cho tài khoản, vùng 52 cho hồ sơ thật. Kiểm đang tải, rỗng, lỗi, thử lại, hủy, xác nhận, xung đột và kết quả sau tải lại. Không đưa tài liệu, tổ chức, audit hoặc tác vụ mẫu vào production.

## 6. Ma trận nghiệm thu dự kiến

| Nhóm | Kiểm bắt buộc |
|---|---|
| AC1 | ADMIN cấp hai vai trò, đăng nhập ngay, email chuẩn hóa trùng và tạo đua, kiểm 403 trực tiếp từ hai vai trò khác |
| AC2 | Đổi quyền, khóa, mở khóa, phiên cũ và request đang chờ, ADMIN tự thao tác, rollback, audit thành công và thất bại |
| AC3 | Lưu rồi F5 trên Web và Mobile mô phỏng, từ chối tự nâng quyền và giả chủ, hai hồ sơ khác nhau đi qua ai.public, đơn vị tài khoản không thành căn cứ |
| AC4 | Bật và tắt chế độ USER, Back/Forward/F5, ẩn khu vực đúng kênh, API vẫn là ADMIN |
| 01 và D3 | Refresh đồng thời, mất phản hồi sau commit, nhiều tab và nhiều phiên cùng chủ, cookie đổi, khóa và hồ sơ muộn, thu hồi, offline, IndexedDB bị chặn, quota, sai khóa và bản mã hỏng |
| 04 | Mất 201/202 trước và sau commit, GET lỗi, nhiều giao dịch, Back/Forward, F5, SSE, Dừng. Đếm riêng POST tạo, gửi, refresh và model giả. Kiểm DB cùng log |
| 52 và 54 | Năm bộ lọc và chi tiết, quay lại, khác phiên, responsive, bàn phím, focus, trình đọc màn hình qua ngữ nghĩa, ảnh dữ liệu thử, production sạch mẫu |
| Migration | DB mới, nâng 003 có dữ liệu, bootstrap lặp, lỗi DDL, transaction lỗi, bảo toàn phiên, audit, tin và run |
| Hồi quy | Chạy baseline trước thay mã, TDD từng lát qua Seam 1, CI 05, audit phụ thuộc, Playwright preview và production riêng. Giữ assertion cũ về thiếu khóa bằng cách tạo lỗi thật. Hai review độc lập sau triển khai |

Mốc thiết kế ban đầu chỉ kiểm lock và Node. Xem [baseline đầy đủ trước thay mã và kết quả sau tích hợp](README.md).
