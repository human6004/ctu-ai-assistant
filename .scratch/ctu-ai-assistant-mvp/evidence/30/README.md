# Ticket 30 · Đăng nhập và gửi câu hỏi từ APK Android

**23/12/2026 · 3/3 AC đạt trên Android Emulator.** Đối chiếu [ticket gốc](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/30-hoi-dap-tren-apk.md), [thiết kế](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/evidence/30/design.md), [ADR-0007](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/docs/adr/0007-phien-android.md), [review](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/evidence/30/review.md) và [hướng dẫn build, cài, kiểm lại](build.md).

Worktree riêng trên `origin/master` tại `204b6a93ec9e40ec0a1fde1654f7d5120a81bd67`. Đã fetch và đối chiếu lại remote. Nhánh đề xuất đã tồn tại nên dùng `codex/30-android-apk-v2`. Giữ nguyên worktree cũ, workflow và dịch vụ làm việc. Tracker ban đầu có 11 done, 38 ready-for-agent, 6 needs-info. Tổng 55 ticket, 119 story, 246 AC gốc. Phụ thuộc duy nhất của 30 là 02.

## Bằng chứng nghiệm thu

| AC và story | Kiểm trên APK cài bằng ADB | Kiểm bổ trợ |
|---|---|---|
| AC1 · 65 | **Đạt.** [Màn hình chọn đích](server.png). Cùng gói chuyển B → A → B giữa hai Caddy độc lập. Ngắt reverse tới A khi còn phiên đã mã hóa, mở lại thấy [lỗi mạng](offline2.png). Chuyển B, kiểm đúng origin, không còn refresh trong kho, ô tài khoản trống và không có history.state trước khi nhập tài khoản B. Từ chối HTTP, cổng không nghe và [chứng chỉ không tin cậy](tls.png). | Node kiểm URL, JUnit kiểm đích và CORS, instrumentation kiểm ghi thất bại. Probe GET /me vô danh. Không theo redirect. Không đưa refresh của A sang B. Khi A ngoại tuyến thì phiên trên A có thể còn hiệu lực đến khi bị thu hồi hoặc hết hạn. |
| AC2 · 1, 59, 63, 66 | **Đạt.** Tài khoản có sẵn, đồng ý lần đầu, đúng email hồ sơ, đổi mật khẩu, đăng nhập lại không hỏi lại, đăng xuất và [đóng tiến trình rồi mở lại](afterlogout.png). Kiểm lỗi dọn kho sau 204. Keystore đọc lại được bản mã, mất liên kết khi đổi đích. Kiểm khóa và đổi vai trò khi ở nền. | Pytest kiểm xoay một lần, không Set-Cookie trên kênh native, khóa đúng phiên, không thu hồi chéo Web và Android. Không có yêu cầu đổi mật khẩu bắt buộc lần đầu trong hợp đồng 01/29. Dùng thông báo đã có, không quyết định nội dung TBD. |
| AC3 · 3, 35, 70, 87 | **Đạt.** ADMIN, USER, LEGAL_OFFICER chỉ có giao diện cá nhân. Mỗi tài khoản tạo hội thoại, gửi tiếng Việt, nhận ba bước SSE và cùng lời giới thiệu. Thử dừng lượt chậm. ADMIN bị ngắt stream sau chunk đầu, GET tiếp có Last-Event-ID, chỉ một câu người dùng. [Mở lại lịch sử](history.png) và [đọc câu trả lời](answer.png). | `test_android_personal_routes_through_proxy` chạy ba vai qua HTTPS với PostgreSQL thử. So sánh chính xác INTRO, phát lại từ cursor, kiểm bản lưu, từ chối ngoài phạm vi, hủy, đối soát và gửi lại cùng khóa vẫn cùng run. Từ chối preflight quản trị. Nghiệp vụ của story 87 chỉ trên Web. |

## Kiểm thiết bị

- **APK thật trên AVD CTU30**, Android API 36 x86_64. Kết quả AndroidJUnitRunner theo thứ tự ADMIN 3/3, USER 3/3, LEGAL_OFFICER 3/3. Đây là ba phương thức kiểm lặp theo ba vai trò, gồm Keystore, lỗi commit và luồng người dùng. Dùng cùng APK và không xóa dữ liệu giữa ba tài khoản. Mỗi lần đầu vào do [runner](check_apk.py) tạo riêng.
- **Vòng đời.** Tạo lại Activity và force-stop rồi mở lại khi còn phiên dẫn về [Hỏi đáp](restarted.png). HOME rồi mở lại, Back đóng ngăn kéo. Mở lịch sử và đọc đúng câu đã gửi. Sửa hạn hai token của đúng phiên thử trong PostgreSQL, khởi động lại trở về đăng nhập và kho không còn bản mã. Hai lượt độc lập dùng PATCH quản trị của Web khi app ở nền, [khóa tài khoản](locked.png) và [đổi vai trò](changed.png) đều trả 200, thu hồi phiên và yêu cầu đăng nhập khi trở lại.
- **Màn hình.** 360×720 và 320×640 dp, không che ô nhập hoặc nút gửi. [Bàn phím AOSP](ime3.png) mở thật, nhập CTU và kiểm Back. Kiểm Enter khi isComposing bằng sự kiện trong WebView, nhập chuỗi có dấu qua điều khiển DOM. Chưa kiểm gõ Telex trực tiếp bằng bộ gõ Việt của bên thứ ba.
- **Mạng.** Cổng 11443 và 12443 chuyển tiếp qua ADB 5057. Hai CA thử công khai chỉ cho localhost trong debug. Thử âm với TLS tự ký có SAN localhost nhưng CA chưa được tin cậy trên 13443, bắt tay bị từ chối. Không hạ kiểm TLS. Một lần chạy bổ sung vượt 20 giây ở bước chờ đăng nhập khi đổi sang B. Đã thấy B được lưu, không có bản mã cũ. Giữ timeout. Chạy lại cùng chiều từ A khi A bị ngắt, sau đó chạy lại khi cả hai trực tuyến đều đạt. Chưa xác định nguyên nhân lần chờ lâu. Không suy rộng thành kiểm chuyển Wi-Fi sang mạng di động thật.
- **Giới hạn.** Không có máy Android vật lý. Playwright dùng Chromium riêng, bao gồm mô phỏng màn hẹp. Không dùng Playwright thay cho AVD. Các ảnh do screencap trên AVD trong nhiều lượt kiểm, gồm cả các bước trước và sau sửa lỗi ghi đĩa. Không lưu ảnh hồ sơ có email. Adapter thử của 02/04 chỉ trong Backend thử. Không dùng model hoặc dataset, không chạy Builder hay Neo4j. Câu trả lời giới thiệu không phải kết luận pháp lý.

## Baseline và chất lượng

| Kiểm | Trước sửa | Sau sửa |
|---|---|---|
| pytest, gồm import, chu trình, Docker production và lớp image | 145/145, 223,57 giây | 153/153, 245,50 giây ở vòng trước PR |
| Node unit | 20/20 | 21/21 |
| Playwright preview | 221/221, 16,9 phút | 221/221, 10,1 phút ở vòng trước PR. Đã kiểm thêm điều kiện trước chuyển chế độ 3/3 |
| Playwright production | 29/29 | 29/29 ca trong cùng bộ đợt 7 + 9 + 6 + 7. Ca Audit Log từng lỗi được chạy thêm 4/4 |
| uv lock, Ruff check và format, mypy strict, ESLint, TypeScript, Vite | Đạt | Đạt |
| FastAPI → OpenAPI → SDK | Sinh lại nhất quán | So hash trước và sau hai lượt sinh lại, không lệch |
| pip-audit, npm audit đầy đủ và runtime | 0 phát hiện | 0 phát hiện |
| Android | Chưa có dự án trên master | assembleDebug, assembleDebugAndroidTest, 4/4 JUnit, lintDebug 0 lỗi, 10 cảnh báo tại worktree và 9 trên bản sạch |
| Git | Worktree mới sạch | diff --check đạt trên 73 tệp dự kiến đưa vào PR |

Chạy lệnh chất lượng như [Ticket 38](../38/README.md#chạy-lại) với `mypy --strict`. Preview 9443. Production dùng bản sao tệp đầu vào của worktree mới, chỉ thay cổng 9443 trong test thành 10443 hoặc 13443, hạn mặc định 120/IP, 60/tài khoản, cách các đợt 62 giây. Preview kiểm thêm tại 14443. Không sửa timeout hay hạ assertion.

Lượt production đầu 28/29 do một GET danh sách khi đổi chế độ. [Review](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/evidence/30/review.md) giải thích và ghi cách ổn định điều kiện ban đầu. Lượt sau đạt 7/7, 9/9, 6/6, 6/7. Ca focus của Audit Log gặp thông báo proxy “Không thể chuyển yêu cầu đến dịch vụ.” ở bước mở danh sách. Chạy lại nguyên nhóm Audit Log cùng mã trên project Docker riêng đạt 7/7. Chưa xác định nguyên nhân proxy gián đoạn. Trên đây là các lượt triển khai ban đầu. Vòng kiểm trước PR chạy lại trọn bộ, xem dưới. Không mở rộng workflow. CI hiện không chạy Gradle/AVD.

## Kiểm gói và bảo mật

- APK debug tại `client/android/app/build/outputs/apk/debug/app-debug.apk`, 6.198.366 byte. SHA-256 `BC6534869D84E0C3091865AC814E5EBD77CC65BA398550B0B7D98C906FC0398F`. apksigner verify xác nhận một chữ ký v2. aapt chỉ thấy INTERNET và quyền nội bộ giới hạn receiver do AndroidX sinh. Không cấp quyền lưu trữ, vị trí, camera hay microphone.
- Quét ZIP và JS không khớp mẫu khóa riêng, token thử, file môi trường, keystore, source map, androidTest, mã fixture mẫu, URL máy thử, tên màn hình hoặc tuyến quản trị và pháp chế đã dò. Chuỗi vai trò ADMIN vẫn có trong kiểu và nhãn dùng chung. Hai chứng chỉ CA công khai của môi trường thử chỉ dùng trong gói debug. Không đưa PEM, APK, cache, signing key hoặc output build vào Git.
- Logcat không khớp các mẫu thử về token, header, mật khẩu, email thử và nội dung trao đổi. Kiểm localStorage, sessionStorage và history.state không có tiền tố token. Preferences riêng chỉ có đích, IV và bản mã. Mã nguồn không đọc header refresh ở JavaScript. Đây là kiểm theo mẫu và luồng thử, chưa phải kiểm toán mọi khả năng rò rỉ.
- Lint cảnh báo phiên bản thư viện và Gradle mới hơn, thư mục tài nguyên, icon, tài nguyên mẫu và commit đồng bộ khi khôi phục đích. Thao tác kho chạy trên executor riêng. Gradle còn thông báo API sẽ thay đổi ở phiên bản 10. Không tắt lint.

## Thay đổi và bàn giao

- `client/android/` gồm Gradle Wrapper và cấu hình build, Manifest, tài nguyên CTU, MainActivity, Backend, CtuSession, SessionStore, BackendTest và SessionTest. `client/capacitor.config.json` đặt origin ứng dụng, tắt ghi log và gỡ lỗi WebView. `.gitignore` loại dữ liệu máy.
- `client/src/app/{main.tsx,AppShell.tsx,page.css,preview.ts}`, `account/{Account.tsx,BackendUrl.tsx}`, `transport/{android.ts,backendOrigin.ts,session.ts,chat.ts}`. React dùng chung 51/52/55 và SDK, phân vùng kho biên nhận theo máy chủ và phiên. APK không nạp giao diện mẫu.
- `client/package.json` và lockfile thêm `@capacitor/core`, `@capacitor/android`, `@capacitor/cli` 9.2.1 cho cầu nối, nền tảng và sync. `@capacitor/app` 9.0.3 cho Back và resume. Override `plist` 5.0.1 cho phụ thuộc công cụ sau cảnh báo audit. Kiểm bằng npm ci, cap sync, Gradle và cài APK. Không thêm thư viện kho hoặc HTTP riêng.
- `src/ctu_assistant/api.py`, `backend/identity.py` cùng gói. Không thêm endpoint hoặc migration. `tests/api/test_identity.py`, `test_conversations.py`, `client/tests/android.unit.ts`, `shell.spec.ts`. Tài liệu AGENTS, README, API_DESIGN, SECURITY, ADR-0007, tracker và thư mục bằng chứng này.
- **39** kiểm đồng bộ hai chiều, theo dõi run chéo kênh, lịch sử, memory, trích dẫn và phản hồi. **47** kiểm toàn ma trận quyền, an toàn xuyên module và truy cập chéo đối tượng. Chưa nghiệm thu hai ticket đó. Chưa build bản phát hành hoặc kiểm máy vật lý.
- Dừng AVD và ADB riêng, dừng hai stack APK và xóa hai volume PostgreSQL thử. Giữ volume certs để dùng lại bản debug. Dịch vụ 8443 vẫn chạy. Xem [cách khởi động và cài lại](build.md).

## Kiểm lại trước PR ngày 23/12/2026

- [Kết luận của hai reviewer, các ca đỏ và 11 cảnh báo](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/evidence/30/review.md#review-trước-pr). Không còn lỗi chặn sau khi kiểm lại. Hai ca logout thiếu một thông tin xác thực đỏ ở 401, sau khi sửa toàn bộ pytest đạt 153/153. Cả hai nhóm phản hồi native quá chậm và ghi Keystore chậm đều có kiểm riêng trong JUnit.
- Bản sao chỉ gồm tệp có trong Git và tệp mới dự kiến commit. Không có node_modules, SDK sinh sẵn, CA cục bộ, tài nguyên sync hoặc output cũ. Chạy uv sync, npm ci, OpenAPI, SDK, lint, typecheck, Vite, Node, Capacitor sync, Gradle debug, gói kiểm, JUnit và lintDebug. Cập nhật ba tệp Java sau sửa thời hạn rồi chạy lại toàn bộ bước Gradle. APK sạch có chữ ký v2 và không có PEM. Tệp JAR của wrapper khớp [SHA-256 từ Gradle](https://services.gradle.org/distributions/gradle-9.8.2-wrapper.jar.sha256). Bản cài cục bộ có hai CA thử riêng để kiểm TLS. Cả hai gói không khớp các mẫu bí mật và fixture đã nêu.
- **Lỗi proxy cũ.** Màn hình lỗi chứa chuỗi của `deploy/Caddyfile:31–37` trước khi đến thao tác focus. Lỗi thuộc bước chuyển yêu cầu tới dịch vụ. Không có log upstream đủ chi tiết để xác định nguyên nhân sâu hơn. Trên project mới, cổng 10443, giữ nguyên kiểm tra và hạn mức, chạy 7/7 + 9/9 + 6/6 + 7/7. Sau một cửa sổ hạn mức, lặp riêng `audit38.spec.ts:157` bốn lần, 4/4 đạt. Không tái hiện lỗi. Chưa có căn cứ quy cho mã Android hoặc khẳng định đã chữa lỗi proxy.
- **Lần chờ đổi đích cũ.** Vị trí là `SessionTest.java:118`, bước chờ biểu mẫu đăng nhập sau khi đã lưu B, chưa nhập thông tin vào B. Giữ ngưỡng 20 giây cho từng điều kiện. Trong vòng kiểm có 7 lượt trên cùng AVD gồm A → B → A → B → A, các ca qua cả khi có kiểm khác chạy song song. Lượt cuối giữ phiên A. Sau khi cài đè APK đã sửa thời hạn, force-stop và mở lại thấy chat. Bỏ reverse của A, chuyển B với LEGAL_OFFICER, khôi phục tuyến A, chuyển A với USER rồi B với ADMIN. Mỗi vai trò qua 3/3, cả bộ mỗi vai gồm nhiều bước mất lần lượt 26,7 / 28,0 / 26,9 giây. Sau logout, force-stop và mở lại thấy màn hình đăng nhập trống. Logcat không khớp cả năm nhóm dấu thử. Không tái hiện timeout của một bước. Các ca giới hạn thời gian native giải quyết rủi ro riêng, chưa có bằng chứng chúng là nguyên nhân lần quá hạn cũ.
- Phân biệt mức kiểm. Pytest chạy API và DB thật với adapter thử, Playwright kiểm Chromium, AndroidJUnitRunner kiểm trên APK cài qua ADB. Chỉ thực hiện các bước CI tương ứng ở máy trước khi push. Trạng thái GitHub kiểm riêng theo SHA của từng run.

- **Xác nhận production lần hai.** Trên cổng 13443 và project Docker riêng, bốn nhóm đạt 7/7, 9/9, 6/6 và 7/7. Cả hai đợt đều đạt đủ 29 ca. Đã dừng stack kiểm, giữ nguyên dịch vụ 8443.
