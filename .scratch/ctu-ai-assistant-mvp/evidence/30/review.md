# Review độc lập · Ticket 30

Ngày 23/12/2026. Hai hướng do tác nhân riêng thực hiện trên thay đổi chưa stage so với `204b6a9`. Reviewer đọc mã, hợp đồng, ticket và test. Người triển khai chạy bộ kiểm, AVD và ghi kết quả. Hai hướng cùng rà lại phần đã sửa. Không dùng nhận xét tĩnh làm kết quả APK.

## Standards Review

- **P2 · Đã sửa.** `src/ctu_assistant/backend/identity.py`, `logout`. Gửi Bearer Web trên kênh Android hoặc ngược lại. Logout đi thẳng tới tra cứu phiên nên thiếu kiểm tra kênh ở đường xác thực chung. Kiểm tra tiền tố trước khi thu hồi. `test_android_logout_cannot_revoke_a_web_session_or_the_reverse` đỏ trước sửa, sau sửa cả hai chiều trả 401 và hai phiên vẫn dùng được.
- **P2 · Đã sửa.** `client/src/transport/session.ts` và `client/src/account/Account.tsx`. Đổi mật khẩu hoặc đăng xuất nhận 204 nhưng kho native lỗi khi dọn. Tác vụ bị coi là thất bại toàn bộ, còn hiển thị hồ sơ đã thu hồi. Xóa phiên RAM ngay sau 204, thoát hồ sơ kể cả khi `forget` thất bại và báo lỗi dọn riêng. Trong WebView, ép đúng lời gọi này thất bại sau API thật. Đã thấy ca đỏ ở màn hình đổi mật khẩu. Kiểm xanh cả hai thao tác và mở lại sau thu hồi. Hai vai trò khác kiểm đường dọn bình thường.
- **P2 · Đã sửa.** `Backend.java`, `CtuSession.select`. Backend cũ có thể trả 401 Problem Details với request ID nhưng không hỗ trợ kênh Android. Trước khi đổi đích, probe vô danh nay phải nhận đúng origin CORS của ứng dụng. Test `anOlderWebOnlyServerCannotReplaceTheSelectedBackend` kiểm cả chuyển hướng và thiếu CORS.
- **P2 · Đã sửa sau khi rà lại.** `SessionStore.java:44–51`, `CtuSession.java:56–61`, `BackendUrl.tsx:17–20`. Xác minh B thành công, commit địa chỉ thất bại sau khi Preferences đã cập nhật RAM. Giao diện vẫn báo ở A. Trên AVD, `failedWriteCannotSilentlySwitchServers` đỏ với `expected:<https://[a].example> but was:<https://[b].example>`. Khôi phục đích A, không phục hồi bí mật, phân biệt lỗi lưu và lỗi mạng. Kho mới trong cùng tiến trình đọc đúng A. Mô phỏng lỗi ghi qua proxy trong test, không làm đầy đĩa thật.
- **P3 · Đã sửa.** `identity.py` lặp phép kiểm kênh tại xác thực, đọc refresh và logout. Một thay đổi tiền tố có thể bỏ sót một nhánh. Dùng chung `matches_channel`, chạy lại toàn bộ pytest.

## Spec Compliance Review

Reviewer đối chiếu ba AC, story 1, 3, 35, 59, 63, 65, 66, 70, 87, ADR-0006/0007, quyền Mobile, hợp đồng 02/04 và ranh giới 39/47. Xác nhận các lỗi chéo kênh, dọn kho sau 204 và sai đích khi ghi lỗi phía trên. Rà lại bản sửa không còn P2 trong phần đã kiểm.

- **Khoảng trống bằng chứng · Đã bổ sung.** `SessionTest.personalChatThroughRealBackend` trước đây có thể thấy trạng thái chờ trước sự kiện SSE. Kiểm thêm danh sách đủ ba bước, nội dung an toàn và đúng một tin người dùng. Với ADMIN, cắt stream của WebView sau chunk đầu rồi đòi lần GET tiếp theo có Last-Event-ID dương. Kiểm Dừng với adapter chậm. Bổ sung Back, đổi đích và khôi phục sau khi đóng tiến trình trên AVD.
- **Hồi quy phát hiện khi chạy production · Đã xử lý.** `client/tests/shell.spec.ts:121` từng ghi thêm một GET danh sách, làm assertion `apiRequests` rỗng thất bại. Rời chat trước khi GET đầu hoàn thành khiến `Chat.tsx` đặt lại cờ khởi tạo rồi đọc lại khi quay về. Đợi HTTP thành công và danh sách trống hiển thị trước khi bắt đầu đo chuyển chế độ. Giữ nguyên mọi assertion lưu lượng, không tăng timeout. Nhóm production chạy lại 7/7. Không sửa nghiệp vụ quản trị.

Hai reviewer kiểm lại độc lập. Không còn Blocking, Major hoặc P2 được báo trong phạm vi review. Giới hạn thiết bị và các lần chạy bổ sung ghi trong [báo cáo](README.md).

## Review trước PR

Hai reviewer mới đọc riêng tiêu chuẩn và đặc tả từ `origin/master` tại `204b6a9`, kể cả tệp mới, sau đó đối chiếu kết quả cũ. Không giao quyền sửa cho reviewer. Ma trận AC và story nằm trong [README](README.md#bằng-chứng-nghiệm-thu). Reviewer kiểm tĩnh, người triển khai chạy lại các ca dưới đây.

| Mức và nguồn | Vị trí, cách tái hiện và ảnh hưởng | Xử lý |
|---|---|---|
| Minor · Standards | `backend/identity.py:325`, `docs/API_DESIGN.md:43`. Bỏ một trong hai thông tin đăng xuất Android vẫn thu hồi phiên dù plugin luôn gửi cả cặp. | Hai ca tham số hóa trả sai trạng thái trước sửa. Chỉ kênh Android bắt buộc đủ Bearer và refresh cùng phiên. Thiếu một trong hai trả 401, sau đó cặp đúng vẫn đăng xuất được. Web không đổi. |
| Minor · cả hai | `transport/android.ts:35–42`, `Backend.java:34–60`, `CtuSession.java:86–151`. Phản hồi nhỏ giọt có thể vượt hạn đọc từng lần, giữ hàng đợi. | JUnit đỏ với `connection still open`. Hẹn ngắt kết nối sau 8 giây cho probe và khóa, 10 giây cho xác thực. Kiểm hạn trong vòng đọc, trước khi lưu và kiểm AbortSignal sau bridge. Giữ tuần tự thao tác phiên. |
| P2 · Spec, Standards xếp Minor | Bản sửa trung gian kiểm hạn sau `store.save`. Cho ghi cục bộ kết thúc sau hạn dẫn tới `SocketTimeoutException` dù đã ghi. Mở lại có thể khôi phục phiên vừa báo thất bại. | `Backend.Deadline.accept` kiểm hạn ngay trước ghi, không phủ nhận lần ghi thành công. Logout giữ nguyên 204 đã nhận. JUnit kiểm từ chối trước khi ghi và giữ kết quả nếu alarm chạy trong khi ghi. Đây là ca mô phỏng trong JVM, chưa đo trực tiếp một server TLS nhỏ giọt. Hạn mạng không tính thời gian chờ executor hoặc ghi Keystore. |
| Minor · Spec | `AGENTS.md:13` còn ghi cả APK chưa kiểm. | Ghi rõ AVD thuộc 30 đã kiểm và 39 còn kiểm liên thông. |
| Minor · lint | Logo launcher lấy nguyên bitmap 3840×3841 từ Web, có nguy cơ tốn bộ nhớ giải mã trên màn hình mật độ cao. | Kiểm trực tiếp kích thước PNG trong ZIP thất bại trước sửa. Đóng gói biến thể 432×432 xxxhdpi từ cùng logo. Kiểm lại ZIP đạt, giữ nguyên ảnh Web. |

Sau khi sửa, hai reviewer cùng xác nhận không còn Blocking, Major, P1 hoặc P2 trong phạm vi. Reviewer không chạy thử thiết bị. JUnit có bốn ca, gồm hai ca hạn mạng và hai ca cấu hình đích.

### Phân loại 11 cảnh báo lint ban đầu

Toàn bộ phát sinh khi thêm Android ở Ticket 30. Đường dẫn tính từ `client/android`, tài nguyên từ `app/src/main/res`. Không suppress. Không thay dependency chỉ vì có bản mới.

| # | Vị trí và mã | Tác động và quyết định trước merge |
|---|---|---|
| 1 | `SessionStore.java:49` · ApplySharedPref | Thấp. Commit khôi phục đích trên executor, cần hoàn thành đồng bộ trước yêu cầu kế tiếp. Giữ. |
| 2 | `gradle/wrapper/gradle-wrapper.properties:3` · AndroidGradlePluginVersion | Thông tin. Gradle 9.9.4 mới hơn 9.8.2. Giữ bản đã xác minh SHA và build. |
| 3 | `app/build.gradle:40` · GradleDependency | Thông tin. CoordinatorLayout 1.4.0 mới hơn 1.3.0 từ mẫu Capacitor. Giữ bộ tương thích đã kiểm. |
| 4 | `drawable-v24/` · ObsoleteSdkInt | Không ảnh hưởng. Thư mục mẫu trống dưới minSdk 26, không vào Git, không có ở bản sạch. |
| 5 | `mipmap-anydpi-v26/` · ObsoleteSdkInt | Thấp. Qualifier trùng minSdk 26 nhưng Android chọn đúng icon. Giữ cấu trúc mẫu. |
| 6 | `xml/config.xml:2` · UnusedResources | Thấp. Capacitor sinh khi sync, không có tham chiếu tĩnh. Không sửa tệp sinh. |
| 7 | `values/strings.xml:5` · UnusedResources | Thấp. package_name theo mẫu, chưa dùng trực tiếp trong UI. Giữ. |
| 8 | `values/strings.xml:6` · UnusedResources | Thấp. custom_url_scheme chưa dùng. Không đăng ký deep link. |
| 9 | `mipmap-anydpi-v26/ic_launcher.xml:2` · MonochromeLauncherIcon | Thấp. Không có phiên bản đơn sắc cho themed icon. Không tự thay bộ nhận diện. |
| 10 | `mipmap-anydpi-v26/ic_launcher_round.xml:2` · MonochromeLauncherIcon | Thấp. Tương tự đối với launcher tròn. |
| 11 | `drawable/ctu.png` · IconLocation | Có ảnh hưởng bộ nhớ. Đã sửa bằng `drawable-xxxhdpi/ctu.png`, kiểm kích thước và khởi động lại. |

Lint cuối tại worktree còn 10 cảnh báo, bản sạch còn 9 do không có thư mục rỗng ở dòng 4. Cả hai đều 0 lỗi.
