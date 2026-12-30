# CTU AI Assistant · Tổng nghiệm thu UI First

**14/12/2026 · Bản nghiệm thu `codex/ui-first-final-acceptance` trên `876135c9bd0d72da0fb7b85f5c2ad77a85950b79`.** Đã fetch và đối chiếu lịch sử `origin/master`.

**UI First Acceptance Gate: PASS trên bản được review.** Đạt 30/30 tiêu chí gốc và 28/28 nhóm UI. 0 Blocking, 0 Major, 0 P2 chặn UI Acceptance. Không dùng ngoại lệ cho tiêu chí UI. Giai đoạn UI First chính thức đóng khi bản này được merge vào `master`. Chưa mở 03–50 trong đợt nghiệm thu.

**Functional Acceptance: DEFERRED** cho chức năng chưa tích hợp. **Android APK Acceptance: chưa kiểm**, thuộc Ticket 30 và 39.

## Phạm vi và căn cứ

[Spec](../spec.md) · [Tracker và DAG](../README.md) · [Ownership đã duyệt](ticket-ownership-audit.md#owner) · [Quy tắc trạng thái](ticket-ownership-audit.md#state) · [Thiết kế mã](../../../docs/CODEBASE_DESIGN.md) · [API](../../../docs/API_DESIGN.md) · [Bảo mật](../../../docs/SECURITY.md) · [ADR](../../../docs/adr/)

- [01](../issues/01-dang-nhap-web.md) và [02](../issues/02-hoi-dap-dau-tien.md) giữ `done`, mỗi ticket 5 tiêu chí. Dùng luồng thật xác thực, đồng ý, hồ sơ, chat REST/SSE và PostgreSQL. Câu trả lời P1 chưa có nguồn văn bản hoặc LLM thật.
- Bản xem trước bật fixture có nhãn để kiểm giao diện chưa nối API. Dữ liệu pháp chế, quản trị, truy xuất, memory, Feedback và đề xuất cơ cấu trong các ca này chỉ là mẫu. Kiểm điều hướng, trạng thái, thao tác hủy và mạng. Không xác nhận ghi DB, quyền server mới, chất lượng AI/KG, tác vụ thật hoặc dữ liệu CTU.
- Đối chiếu theo thứ tự ô gốc trong mỗi ticket. Số trong bảng là vị trí ô, không tạo mã tiêu chí mới. Một nhóm có thể được kiểm bởi nhiều ca hoặc nhiều tiêu chí.

| Ticket đã merge | Mốc trên master | Status | Tiêu chí UI | Nhóm UI | Bằng chứng chính |
|---|---|---|---:|---:|---|
| [51 · Khung](../issues/51-khung-ung-dung-va-dieu-huong.md) | `1e1c03c` #2 | done | 5/5 | 3/3 | [shell](../../../client/tests/shell.spec.ts), [identity](../../../client/tests/identity.spec.ts), [user](../../../client/tests/user.spec.ts) |
| [52 · USER](../issues/52-ui-user.md) | `f3cd6bd` #5 | done | 6/6 | 8/8 | [chat](../../../client/tests/chat.spec.ts), [user](../../../client/tests/user.spec.ts) |
| [53 · LEGAL_OFFICER](../issues/53-ui-legal-officer.md) | `eda4f8b` #6 | done | 6/6 | 6/6 | [legal](../../../client/tests/legal.spec.ts) |
| [54 · ADMIN](../issues/54-ui-admin.md) | `e214bb0` #7 | done | 7/7 | 6/6 | [admin](../../../client/tests/admin.spec.ts), [legal](../../../client/tests/legal.spec.ts) |
| [55 · Mobile](../issues/55-ui-mobile.md) | `876135c` #8 | done | 6/6 | 5/5 | [mobile](../../../client/tests/mobile.spec.ts), [viewport](../../../client/tests/mobile.unit.ts) |

## Đối chiếu 30 tiêu chí gốc

| Ticket · ô | Kết quả | Quan sát và đối chứng |
|---|---|---|
| 51 · 1 | PASS | Đăng nhập, đồng ý, thiếu hồ sơ và thử lại chặn đúng lúc. Vào ứng dụng có một header, một điều hướng chính, mở được Chat và hồ sơ. |
| 51 · 2 | PASS | Bốn mục cá nhân của USER, thêm pháp chế cho LEGAL_OFFICER và cả quản trị cho ADMIN. Tiêu đề và mục đang chọn khớp. Mở trực tiếp tuyến ngoài quyền không hiện nội dung. |
| 51 · 3 | PASS | ADMIN → USER → ADMIN giữ danh tính, vai trò và lối trở về. Không gọi API đổi quyền hoặc giả danh. |
| 51 · 4 | PASS | Thu gọn sidebar, mở drawer, Tab, Enter, Escape, trả focus. Kiểm tràn ngang, tên nút và khả năng mở lại trên tablet, điện thoại. |
| 51 · 5 | PASS | Chat và tài khoản dùng chung nhận diện CTU và token giao diện. Gửi rồi tải lại đúng bản lưu. Đổi chủ không giữ nội dung, menu, chế độ hay dùng UUID cũ để đọc tin. |
| 52 · 1 | PASS | Gửi “Trợ lý làm được gì?”, xem tiến trình SSE, đổi hội thoại và F5. Mất SSE chỉ đọc lại bằng GET. `UNAVAILABLE` giữ cảnh báo, không ghép căn cứ mẫu. |
| 52 · 2 | PASS | Lọc tiêu đề trong danh sách của chính chủ. Xem thử đổi tên, xuất, xóa, chia sẻ đúng một cặp hỏi đáp và người được xem. Thiếu cặp thì khóa thao tác. Không báo đã thực hiện. |
| 52 · 3 | PASS | Lọc từ khóa, số hiệu, lĩnh vực, hiệu lực và ngày xét trên bản đã phát hành. Quay lại giữ bộ lọc trong phiên. Không tạo chat hay đưa bản rà soát vào kết quả. |
| 52 · 4 | PASS | Kết quả và Citation mở đúng điều khoản, phiên bản, nguyên văn, số hiệu, cơ quan, ngày và sửa đổi. Đổi từ 30/06 sang 01/07/2025 giữ Citation cũ. Thiếu tệp có thông báo, không có liên kết hỏng. |
| 52 · 5 | PASS | Hồ sơ, mật khẩu và đăng xuất dùng 01. Đơn vị, chức danh, cách xưng hô và xóa memory là mẫu. Không lưu lựa chọn, không có bộ chọn vai trò hay công tắc ghi nhớ. |
| 52 · 6 | PASS | Phân biệt tải, trống, không khớp và lỗi nguồn. Bỏ lọc, quay lại hoặc thử đọc lại được. Không suy ra thiếu quy định từ lỗi tải. |
| 53 · 1 | PASS | Số văn bản, release đang phục vụ, cảnh báo và số chờ khớp danh sách. Đi đúng mục. Phân biệt chưa có release, đang tải, rỗng và lỗi. |
| 53 · 2 | PASS | Lọc, mở văn bản, xem điều khoản, phiên bản và chuyển tiếp. Sửa thử metadata rồi hủy trả giá trị ban đầu. Bản đã sửa chưa phát hành tách khỏi bản đang phục vụ. |
| 53 · 3 | PASS | Kiểm căn cứ, dẫn chiếu, sửa đổi, thay thế, bãi bỏ ở hai chiều, ngày, nguồn và đích. Thiếu đích, chưa xác minh, thiếu nguồn hoặc nguyên văn lệch có chỉ dẫn riêng. |
| 53 · 4 | PASS | Nhập căn cứ hoặc lý do bác rồi hủy. So sánh báo cáo hai release. Chỉ `Verified` cho xem trước duyệt sang `Approved`. Bản lỗi bị chặn, không đổi trạng thái. |
| 53 · 5 | PASS | Chi tiết chỉ có câu gốc, câu viết lại, trả lời, căn cứ, `release_id` và ghi chú của lượt chia sẻ. Thử bốn nhóm lỗi. Không mở lượt khác, toàn hội thoại hay memory. |
| 53 · 6 | PASS | USER bị chặn. LEGAL_OFFICER và ADMIN xem được pháp chế. LEGAL_OFFICER không có lệnh kích hoạt, rollback, cấp tài khoản hay cấu hình model. |
| 54 · 1 | PASS | Dashboard dẫn tới đúng công cụ và trạng thái tải, trống, lỗi. USER, LEGAL_OFFICER và ADMIN ở chế độ USER bị chặn kể cả qua lịch sử. Trở lại đúng tài khoản. |
| 54 · 2 | PASS | Lọc theo vai trò, trạng thái. Thử cấp USER hoặc LEGAL_OFFICER, đổi vai, khóa và mở khóa. Có lỗi đầu vào, hủy được, phiên thật giữ nguyên. |
| 54 · 3 | PASS | Cây chỉ đọc tại 01/01/2025 và 10/12/2026. Tách hiển thị, liên hệ và đầu mối. CC-04 có căn cứ chuyển sang chờ xác minh, 53 xem cùng đề xuất trong tab. |
| 54 · 4 | PASS | Chọn nhiệm vụ, profile, kiểm endpoint lỗi và hủy. Tách local với API thử. Không lộ khóa, gọi model, tự chuyển cloud hoặc xác nhận đã kết nối thật. |
| 54 · 5 | PASS | Trên chi tiết chung, tách duyệt nội dung, kích hoạt `Approved → Active` và rollback `Retired → Active`. Có người, thời điểm và lý do chặn. Active thật không đổi. |
| 54 · 6 | PASS | Lọc Audit Log theo người, thời gian và hành động. Đọc đối tượng, kết quả và `request_id`. Nhật ký chỉ đọc, tách khỏi log tác vụ, không hiện khóa, chat hay memory. |
| 54 · 7 | PASS | Mở tác vụ đang chạy hoặc lỗi. Kiểm sức khỏe dịch vụ, p50/p95, hàng đợi, GPU và KV cache. Phân biệt 0, chưa đo và lỗi. |
| 55 · 1 | PASS | Ba vai trò trên Mobile chỉ có bốn mục cá nhân. Web hẹp giữ quyền Web. Tuyến bị chặn không tải giao diện nghiệp vụ. |
| 55 · 2 | PASS | Chạm mở và đóng danh sách, chọn cũ, tạo mới, F5 đúng hội thoại. Tiêu đề và tin dài không gây tràn ngang. |
| 55 · 3 | PASS | Nhập tiếng Việt nhiều dòng, ghép dấu không phát gửi. Kiểm cuộn, tự giãn, giữ nháp khi xoay và bật tắt bàn phím. Tin cuối, ô nhập và nút gửi tránh safe area. |
| 55 · 4 | PASS | Một lượt qua 02, có tiến trình và kết quả. Ngắt SSE hoặc mất phản hồi 202 không tự POST lại. Đọc lại lịch sử, không thay bằng mẫu. |
| 55 · 5 | PASS | Mở kết quả rồi quay lại đủ năm bộ lọc. Chạm Citation đúng phiên bản và nguyên văn, giữ vị trí đọc. Có tải, trống, lỗi, thiếu nguồn. |
| 55 · 6 | PASS | Đo vùng chạm các nút chính từ 44 px, kiểm menu, quay lại, gửi và đóng chi tiết ở cả ba kích thước. Không chồng lấn hoặc ra ngoài vùng nhìn thấy trong ca đã kiểm. |

## Đối chiếu 28 nhóm UI đã duyệt

Tham chiếu cột cuối tới các bộ Playwright trong bảng ticket. Các nhóm ngoài 30 ô gốc được đối chiếu theo phần “Phạm vi UI đã duyệt” trong từng ticket và Comments, không cộng thêm ô vào tracker.

| Ticket | Nhóm | Bằng chứng bổ sung | UI |
|---|---|---|---|
| 51 | Khung và thành phần dùng chung | `identity` và `shell` kiểm lỗi hồ sơ, lỗi tải Chat, thử lại, luồng 01 và 02. | PASS |
| 51 | Menu, tuyến và chế độ ADMIN | `shell` và `admin` kiểm truy cập trực tiếp, Back, Forward, F5 và chuyển lại đúng tài khoản. | PASS |
| 51 | Điều hướng và khả năng tiếp cận | `shell`, `user`, `mobile` và axe kiểm hai nút hồ sơ, bàn phím, UUID sau đổi chủ cùng tab và khác tab. | PASS |
| 52 | Chat, chọn hội thoại và điều hướng | `Review52`, `Race52`, `Switch52`, `Guard52` và ca mới giữ 201, mất 202, GET muộn, mất khóa, thử lại chỉ đọc. | PASS |
| 52 | Tiến trình và hỏi làm rõ · J1 | `Layout52 J1 J2` tách chờ, quá tải, đứt, dừng mẫu, dữ kiện thiếu, bổ sung và không thể tiếp tục. | PASS |
| 52 | Kết quả và các vế · J2 | `Layout52 J1 J2` và `mobile` kiểm ANSWERED, PARTIAL, CLARIFY, ABSTAINED, UNAVAILABLE, phần thiếu và căn cứ từng vế. | PASS |
| 52 | Áp dụng, liên hệ và khuyến cáo | Tình huống chung, riêng, giả định, hỏi thay, thời điểm, chuyển tiếp, xung đột, ba mức liên hệ và vị trí F-08. Câu chữ TBD. | PASS |
| 52 | Quy trình, hồ sơ và biểu mẫu | Kiểm các bước, hồ sơ chưa đủ, Form chưa rõ nguồn hoặc hiệu lực. Không tự tạo hạn hoặc tệp. | PASS |
| 52 | Tra cứu và chi tiết căn cứ · J3 | `user` kiểm lọc, đổi phiên bản và chi tiết chung. `Privacy52` kiểm không mang năm trường qua đăng xuất. | PASS |
| 52 | Lịch sử, hồ sơ và Cài đặt | Lọc cục bộ, bản lưu, căn cứ cũ, cảnh báo đổi release, xuất một hoặc tất cả, hủy xóa hội thoại và memory mẫu. | PASS |
| 52 | Feedback · J5 | `Layout52 J5`, `Review52 E7` kiểm bốn lựa chọn, tìm lại, thiếu căn cứ, lỗi nguồn, thiếu hoặc nhầm cặp và hủy ghi chú. | PASS |
| 53 | Tổng quan pháp chế | `legal` đối chiếu số chờ và đích của từng cảnh báo với danh sách. | PASS |
| 53 | Quản lý văn bản và tiếp nhận · J4 | Tạo, sửa, hủy, lịch sử xóa mềm và bàn giao tệp minh họa. Chưa chốt metadata hoặc B-06. | PASS |
| 53 | Phiên bản, hiệu lực và quan hệ | Dòng thời gian, chuyển tiếp, quan hệ hai chiều có căn cứ, tình huống thiếu đích và phân biệt đề xuất. | PASS |
| 53 | Đối chiếu và xác minh | Đoạn nguồn, lỗi lệch hoặc thiếu tệp, chấp nhận hoặc bác CC-04. Xác minh một mục không duyệt cả release. | PASS |
| 53 | Graph Release · J6 | Một danh sách và chi tiết ở `#/legal/releases`. Hiện tiến trình dựng mẫu, lỗi, báo cáo, so sánh và duyệt nội dung. Không chạy Builder. | PASS |
| 53 | Phản hồi · J5 | Hàng đợi chung, lọc, phân loại, chuyển đầu mối, người xử lý, ghi chú và lịch sử. Kiểm giới hạn dữ liệu một lượt. | PASS |
| 54 | Tổng quan quản trị và tài khoản | `admin` mở `#/legal/feedback/admin` với bộ lọc chuyển tới ADMIN, không nhân đôi hàng đợi hoặc số đếm. Hủy sửa tài khoản. | PASS |
| 54 | Đơn vị và đầu mối | CC-04 thiếu căn cứ hoặc chờ xác minh. Chuyển từ ADMIN sang đối chiếu của 53 trong cùng tab, F5 bỏ thay đổi mẫu. | PASS |
| 54 | Cấu hình model | Đầu vào sai, chưa thử, đang thử, kết quả mẫu và hủy. Thử không đồng nghĩa lưu. | PASS |
| 54 | Vận hành Graph Release · J6 | Thao tác gắn vào cùng `release_id` của 53. Hai bước có người và thời gian riêng, kể cả cùng ADMIN. Chặn rollback khi không còn đích. | PASS |
| 54 | Tác vụ và giám sát cơ bản | Tiến trình, tác vụ lỗi, log đã che và số liệu thiếu. Không suy diễn SLA. | PASS |
| 54 | Audit Log | Kiểm lọc, kết quả lỗi, chỉ đọc, giới hạn trường và phân biệt với log tác vụ. | PASS |
| 55 | Kênh và điều hướng | `mobile` so Web hẹp với Mobile, ba vai, drawer cảm ứng, tuyến bị chặn và phục hồi lựa chọn. | PASS |
| 55 | Ô nhập, bàn phím và vùng đọc | IME, Enter, submit, chạm, xoay, nháp, dừng mẫu, mất SSE, vùng nhìn bị dịch và chiều cao còn 220 px. | PASS |
| 55 | Đọc và tra cứu | Dùng lại 12 tình huống của 52, nhiều vế, xung đột, liên hệ, quy trình, Form, ngày Citation độc lập và khôi phục cuộn. | PASS |
| 55 | Lịch sử, hồ sơ, memory và Feedback | Chạm mở hộp thoại dài, bàn phím vẫn thấy Hủy, ghi chú riêng từng lượt, không có kho đồng bộ mới. | PASS |
| 55 | Địa chỉ Backend nếu dùng biểu mẫu | Chỉ là đề xuất. Kiểm HTTPS, địa chỉ chứa thông tin đăng nhập và lỗi kết nối mẫu. Không gửi tới URL nhập thử. 30 quyết định cấu hình thật. | PASS |

## Follow-up và bằng chứng sửa lỗi

### 51 · P2 UUID cũ · Đã sửa trong bản nghiệm thu

- **Red trên master.** Giữ nguyên mã chạy của `876135c`. USER A hỏi “Xin chào”, mở Lịch sử rồi Tài khoản, đăng xuất, USER B đăng nhập. Chạy `user.spec.ts -g "Đổi tài khoản rồi Back" --repeat-each=2`. Hai cách đổi cùng tab và khác tab đều thất bại cả hai lần. UUID của A còn trong `history.state.conversation` khi rời Chat và khi duyệt mục cũ. Không quan sát thấy B đọc được tin hoặc tiêu đề của A trên bản gốc.
- **Nguyên nhân.** Điều hướng sao chép trạng thái Chat sang trang khác. Đăng xuất chỉ thay mục đang mở. Khi quay lại mục cũ, xử lý trước đây phụ thuộc AppShell đã đăng nhập.
- **Green.** [main.tsx](../../../client/src/app/main.tsx) và [navigation.ts](../../../client/src/app/navigation.ts) xử lý mục được mở lúc khởi tạo và ngay khi nhận `popstate`, kể cả lúc chưa vào khung. Xóa trạng thái đang mở khi đã đăng xuất. [AppShell.tsx](../../../client/src/app/AppShell.tsx) chỉ chuyển dữ liệu cần cho tuyến đích. [Chat.tsx](../../../client/src/chat/Chat.tsx) loại UUID chưa xác minh khỏi mục đang mở trước khi đọc, chỉ chọn từ hội thoại đã biết của phiên hiện tại hoặc danh sách do API trả về cho chủ hiện tại.
- **Kiểm đổi chủ.** So trạng thái, URL, localStorage, sessionStorage, giao diện và đường dẫn API qua Back → F5 → Back tới Chat → Forward. Không thấy UUID thô của A trong các vị trí kiểm, không gửi request theo ID của A, không hiện tên hoặc nội dung cũ. Kiểm thêm Back/Forward khi đã đăng xuất, đăng nhập từ tab khác và đổi chủ khi đang chờ 201 hoặc SSE.
- **Cùng chủ.** Mục Chat mới dùng một tham chiếu ngẫu nhiên và dấu băm SHA-256 của tham chiếu cùng ID. Không ghi UUID hội thoại dạng rõ vào lịch sử mới. Khi tải lại, so dấu băm với ID trong danh sách đã xác thực. Không dùng dấu băm để cấp quyền hoặc tạo địa chỉ request. Không ghi token, nội dung, tiêu đề hoặc UUID vào Web Storage. Liên kết tạo muộn chỉ có trong bộ nhớ của khung. Đăng xuất rồi đăng nhập lại cùng chủ, Back chỉ đọc bản lưu sau khi đã xác minh, không lấy lại bản nháp. F5 đọc danh sách trước khi GET đúng tin nhắn, không gửi lại lượt hỏi.
- **Kiểm cả bản chụp sự kiện.** Trước vòng sửa cuối, A hỏi → Tài khoản → đăng xuất → B đăng nhập → Back. Dù `history.state` đã sạch, một listener vẫn đọc được UUID của A từ `PopStateEvent.state`. Sau sửa, kiểm trên Chromium cả lúc tạo và lúc Back. Không còn UUID thô ở các vị trí này, không có GET theo ID cũ. Mục dạng cũ được xử lý khi truy cập, kể cả bản chụp sự kiện tới các listener chạy sau trình xử lý của ứng dụng.
- **Hai ca đọc lại.** F5 với GET danh sách lỗi → Lịch sử → Thử lại thành công → chặn GET danh sách → Back. Trước sửa không đọc được tin. Sau sửa dùng danh sách đã xác minh trong phiên, một GET tin và không tải lại danh sách. Khi đổi chủ, F5 trên Chat của A rồi Forward qua Lịch sử tới Chat B từng bị kẹt ở lỗi của A. Bản sửa phân biệt mục đọc, ghi nhận đúng một GET tin B và không gọi ID A.
- **Giới hạn.** [History.replaceState](https://developer.mozilla.org/en-US/docs/Web/API/History/replaceState) thay mục hiện tại. Mục chưa được mở lại có thể còn trạng thái từ bản cũ. Không tuyên bố đã xóa toàn bộ lịch sử. Nếu mất liên kết tạo muộn, danh sách lỗi hoặc thiếu ID trong cửa sổ 100 hội thoại và không có bằng chứng của phiên, UI chặn đọc, cho thử lại hoặc chọn lại. Không suy từ tiêu đề hay thứ tự. [04](../issues/04-noi-lai-va-huy.md) giữ đối soát và chống trùng server. [29](../issues/29-cap-va-quan-ly-tai-khoan.md) giữ khóa phiên và khôi phục mã hóa. Bộ giả lập khóa trong test 52 chỉ kiểm giao diện tích hợp.
- **Refactor và kiểm lại.** Gom cách lấy tham chiếu trang, giữ liên kết 201 ở cả mục ban đầu và mục quay lại bằng menu. Tái hiện đỏ rồi kiểm xanh bốn tình huống từ review. Năm ca trước/sau 201, chuyển nhanh khi GET chậm, lần F5 thứ hai sau lỗi danh sách và `/` → `#/chat` đạt 5/5 trên Docker production, sau đó đạt trong bộ Compose đầy đủ.

### 51 · P3 tên nút hồ sơ · Đã sửa trong bản nghiệm thu

Trước sửa, hai ca mới của `shell` và `mobile` thất bại vì nhãn cố định che tên hiển thị. Quét axe-core 4.14.1 trên tài khoản ADMIN thử và đọc cây accessibility của hai nút trước và sau sửa.

| Tập kiểm | Trước sửa | Sau sửa |
|---|---:|---:|
| Header Web 6 kích thước và Mobile 3 kích thước | 4 lần `label-content-name-mismatch` ở `.shell-account` | 0/9 |
| Drawer Web 4 kích thước và Mobile 3 kích thước | 6 lần ở `.drawer-profile` | 0/7 |
| Hồ sơ, Lịch sử, Tài khoản, Tra cứu trên cả hai kênh, tổng quan Pháp chế và Quản trị trên Web | Không dùng làm mốc trước sửa | 0/48 |

Avatar mang tên “Hồ sơ cá nhân”. Nút lấy thêm email và vai trò khi dòng chữ này hiện, ví dụ “Hồ sơ cá nhân ‹email› Quản trị viên”. Header chỉ có avatar giữ tên ngắn. Kiểm bằng `ariaSnapshot()`, `toHaveAccessibleName`, Tab, Enter, Escape, focus trong hộp thoại và trả focus khi đóng. Không đổi bố cục hoặc thêm dependency cho sản phẩm. **64 lượt `axe.run()` toàn trang sau sửa, 0 vi phạm được báo** trên 46 trạng thái Web và 18 Mobile. Chưa kiểm bằng trình đọc màn hình thật.

### 01 · F5 khi refresh đang chạy · Giới hạn đã được tác giả chấp nhận

[Comments 01](../issues/01-dang-nhap-web.md#refresh-f5) · [Kiểm soát phản hồi trong trình duyệt](../../../client/tests/identity.spec.ts) · [Kiểm xoay một lần, đồng thời và CSRF](../../../tests/api/test_identity.py)

- Để API thật xử lý POST `/api/v1/auth/refresh` trong ngữ cảnh HTTP riêng. Giữ phản hồi 200 có `Set-Cookie` ngoài trình duyệt, kiểm cookie trình duyệt chưa đổi và đang giữ khóa `ctu-session`, rồi F5. Kỳ vọng tự duy trì đăng nhập thất bại **6/6** lần trên USER, LEGAL_OFFICER và ADMIN, mỗi vai hai lần. Đây là thử mất phản hồi có kiểm soát, không đo tần suất xảy ra ngoài thực tế.
- [identity.py](../../../src/ctu_assistant/backend/identity.py) tiêu thụ phiên cũ và cấp phiên mới trong cùng giao dịch. [session.ts](../../../client/src/transport/session.ts) của trang mới chỉ còn cookie đã tiêu thụ. Refresh trả 401 trước khi đọc hồ sơ. [Web Locks](https://www.w3.org/TR/web-locks/) giúp tuần tự hóa giữa các trang còn hoạt động. Hủy trang giải phóng khóa nhưng không bảo đảm giao cookie. Tab khác cùng cookie có thể phải xác thực lại. BroadcastChannel không chuyển token.
- **Từ chối an toàn.** Không có yêu cầu `/me` hoặc hội thoại trong cửa sổ lỗi, không hiện email cũ. Đăng nhập lại ngay được, F5 bình thường đúng chủ. Ba ca lỗi, hai tab tải đồng thời và lỗi hồ sơ lặp hai vòng đạt 10/10. Đây là bằng chứng cho từ chối và phục hồi thủ công, chưa khắc phục mất phiên.
- **Quyết định của tác giả ngày 14/12/2026.** Chấp nhận người dùng phải đăng nhập lại nếu F5 sau khi token đã xoay nhưng trước khi trình duyệt nhận cookie mới. Giữ xoay refresh token một lần, từ chối phát lại token cũ, giữ CSRF, HttpOnly và Web Locks. Không thiết kế lại xác thực trong UI First. Đây là giới hạn trải nghiệm đã được chấp nhận. Lỗi mất phiên chưa được sửa. Giữ follow-up để đánh giá khả năng tự khôi phục phiên khi triển khai 29.
- **Ảnh hưởng Gate.** Tiêu chí 3 của 01 đòi từ chối token đã xoay. Điều hướng và F5 bình thường của 51–55 đã đạt. Cửa sổ mất phản hồi không làm sai danh tính, đọc chéo hoặc phát lại lượt hỏi trong ca kiểm. Giữ follow-up riêng như biên bản 54–55, không dùng ngoại lệ để bỏ qua tiêu chí UI.

## Bằng chứng chạy trên bản cuối

Windows, Node 24.15.0, npm 11.12.1, Python 3.12, Docker Compose riêng và Playwright Chromium headless. [Cách chạy Web và xem trước Mobile](../../../README.md#xem-trước-web-và-mobile) · [Cách dựng môi trường kiểm](../../../README.md#kiểm-thử-ticket-01) · [Script chạy toàn bộ Web](../../../deploy/test-web.ps1).

| Kiểm tra | Mốc master đã cung cấp | Kết quả bản nghiệm thu |
|---|---:|---|
| Node `--test` với `mobile.unit.ts`, `navigation.unit.ts`, `sessionViews.test.ts` trong `client/tests` | 19 | **19/19** |
| `uv run pytest` | 54 | **54/54** trong 68,61 giây |
| `deploy/test-web.ps1`, một worker, fixture bật trong stack thử | 143 | **156/156** trong 5,6 phút. Identity 16, Chat 9, Shell 5, USER 73, Legal 20, Admin 19, Mobile 14 |
| Docker production, `VITE_UI_PREVIEW=0`, `shell.spec.ts` | 5 | **5/5** trong 16,4 giây |
| `npm --prefix client run typecheck` và `npm --prefix client run build` | | TypeScript và Vite đạt. Còn hai cảnh báo `MODULE_LEVEL_DIRECTIVE` từ lucide-react. |
| `uv lock --check`, Ruff check, Ruff format --check và mypy trên `src tests` | | Đạt. Định dạng và mypy kiểm 14 tệp. |
| `npm --prefix client audit` và `audit --omit=dev` | | Cả hai báo 0 lỗ hổng tại thời điểm chạy. |
| Đối chiếu Git và tracker | | `git diff --check` đạt. Đã kiểm riêng Markdown mới, các liên kết nội bộ được thêm hoặc sửa và 30 dòng tiêu chí, 28 dòng nhóm UI trong báo cáo. |

- **Chênh lệch 13 ca so với master.** Từ 143 lên 153 gồm ba ca Identity, hai ca duyệt khi đã đăng xuất và đổi chủ khác tab, năm ca hồi quy điều hướng. Vòng xuất bản bổ sung ba ca USER, gồm đăng nhập lại cùng chủ, Back khi danh sách lỗi lần nữa và Forward qua Lịch sử sau F5 ở mục khác chủ. Đối chiếu ID thật từ phản hồi hoặc đường dẫn request với dấu băm, giữ các kiểm tra nội dung, quyền và số POST. Shell và Mobile tăng kiểm tra. Không bỏ ca hoặc hạ assertion. Không cộng lượt lặp, kiểm đỏ, kiểm production hay axe vào 156.
- **Kích thước.** Web 1440×900, 1024×768, 820×1180, 768×1024, 390×844 và 320×640. Mobile 320×640, 390×844 và 844×390. Kiểm Chromium cảm ứng bằng `hasTouch`, `isMobile`, cầu nối Capacitor giả lập và đường dẫn preview `?channel=mobile`. Kiểm IME qua CDP, visual viewport, safe area ngang 44 px hai bên và 21 px phía dưới. Đã xem ảnh chụp của khung, Chat, drawer, Tra cứu, bàn phím, Feedback, chế độ USER, J5, J6, cơ cấu và dashboard. Không suy ra kết quả bàn phím, WebView hoặc thiết bị Android thật.
- **Production.** Dựng project Compose thử riêng bằng [start.ps1](../../../deploy/start.ps1) và cấu hình mặc định. Giữ 120 yêu cầu/IP và 60/tài khoản trong 60 giây. Stack preview dùng đúng 600/IP, 60/tài khoản của script có sẵn. Không sửa giới hạn production. Dùng dữ liệu và bí mật thử riêng, đã dừng và gỡ stack thử.
- **Tệp tĩnh.** So sánh theo đường dẫn và byte giữa `client/dist` và `/srv` của proxy Docker, khớp 23/23, chỉ một tệp JS. SHA-256 của chuỗi nối đường dẫn UTF-8 và 32 byte SHA-256 từng tệp theo thứ tự đường dẫn là `1733aba7a90ae6801018c8edb438026848e4138796a685cd5dfc2c2e93cc1f06`. Không thấy map, JSON, chunk fixture hay 42 dấu hiệu mẫu đã dò, gồm CC-04, PH-101, GR-06 và nhãn dữ liệu mẫu.
- **Kiểm động production.** Hai ca bổ sung thử `?VITE_UI_PREVIEW=1&channel=mobile` trên Web và `channel=web` trên cầu nối Mobile mô phỏng. Cả 2/2 giữ đúng kênh, chỉ tải một JS và không hiện mẫu trên Tra cứu, Tài khoản, Pháp chế, Quản trị. Không dựa vào duy nhất việc tìm chuỗi trong bundle.
- **Bí mật.** Đối chiếu bốn giá trị ngẫu nhiên của stack thử với tệp tĩnh, log Compose, cấu hình và lịch sử image, cấu hình container API và proxy. Không khớp. Quét bảy mẫu nhận diện khóa, token và thông tin đăng nhập trong 18 tệp thay đổi. Duy nhất ca nhập URL sai ở `mobile.spec.ts` trùng mẫu. Đã đối chiếu chính dòng đó có sẵn trên master, dùng tên miền `.example` và chỉ kiểm từ chối đầu vào. Không phát hiện bí mật trong phạm vi quét.
- **Nhận diện bản đã thử.** Tám tệp mã và test thay đổi trong `client` có SHA-256 tổng hợp `f6de0e3a1aa6c04f6014526e8031b6518da72afc52f0ba19755b394333b06565`. Tính như với bản tĩnh ở trên, dùng đường dẫn từ gốc repo với dấu `/` và nội dung UTF-8 chuẩn hóa xuống dòng LF. Không tính tài liệu vào giá trị này.

## Review độc lập và giới hạn

Hai trục đọc độc lập theo `code-review` so với `876135c`. Đã đối chiếu cả tài liệu và báo cáo mới. Người rà soát đọc mã, test và bằng chứng, không chạy lại bộ kiểm riêng. Các PR #2, #5–8 đã merge nhưng thông báo tự động trên GitHub không có kết quả review mã. Không coi các thông báo đó là phê duyệt.

### Standards

Phát hiện ban đầu hai P2 ở liên kết tạo trước 201 khi quay lại bằng menu và mất liên kết A khi chuyển nhanh trong lúc GET B đang chờ. Một nhận xét nhỏ về lặp cách lấy tham chiếu. Đã thêm hồi quy, sửa và dùng chung `currentViewRef()`. Rà tài liệu thấy liên kết 52 trỏ về lần triage trước. Đã chuyển tới [kết quả mới](../issues/52-ui-user.md#final-52). Khi review trước khi xuất bản, phát hiện UUID dạng rõ qua sự kiện và lỗi Forward qua Lịch sử. Đã sửa và đối chiếu lại 8 tệp mã và kiểm thử. Thay các kiểm tra phụ thuộc UUID rõ bằng đối chiếu tham chiếu với ID của request hoặc phản hồi thật. Còn nhận xét nhỏ về cách chờ 201 lặp ở hai lượt Mobile. Không còn Blocking, Major hoặc P2.

### Spec

Phát hiện ban đầu ba P2, gồm trường hợp trước 201 cũng được Standards phát hiện, F5 lần hai sau lỗi tải danh sách và chọn lại Hỏi đáp từ đường dẫn gốc. Cả ba đã có kiểm thử và được kiểm lại sau sửa. Vòng trước khi xuất bản bổ sung ca Back khi danh sách lỗi lần nữa và Forward qua Lịch sử sau F5. Cả hai được tái hiện rồi sửa, kèm kiểm tra đăng nhập lại cùng chủ. Đã review lại 8 tệp mã và kiểm thử. Không còn Blocking, Major hoặc P2 thuộc phạm vi UI. Không thay hợp đồng API, triển khai hộ 04/29 hoặc cấp ngoại lệ.

### Minor và giới hạn còn lại

- **52.** Ngày mặc định tính lúc nạp module, truyền trực tiếp `steps` khi kết thúc và độ dài `useChat`. Chưa có lỗi ở các mốc và tình huống chuyển lượt đã kiểm. Tránh mở rộng refactor logic phiên.
- **53.** Có khai báo CSS ghi đè cho `summary`, hình thức cảnh báo và một số chuỗi mẫu còn nằm trong component. Không thay đổi thao tác, quyền, số liệu đối chiếu hay kết quả quét production.
- **54.** CSS trạng thái vô hiệu hóa trùng một phần, khung chờ của `ReleaseOperations` chưa đồng nhất, lỗi URL dùng `role="alert"`. Danh sách tác vụ mẫu có đủ tổ hợp nên chưa có nhánh trống với dữ liệu thật. Kiểm lại khi nối 35. Không cản luồng đã duyệt.
- **55.** CSS màn hình thấp và bàn phím mở còn lặp. Kiểm vùng nhìn và vùng chạm đạt. Cảnh báo build của lucide-react không làm lỗi bundle hoặc kiểm trình duyệt.
- **01–02.** Giới hạn khi mất phản hồi refresh đã được tác giả chấp nhận như trên. Giữ các ghi chú N2–N4 trong lịch sử 02 theo phạm vi cũ, không tuyên bố đã xử lý. Không nghiệm thu mở rộng chức năng hoặc phân quyền Backend ở giai đoạn này.

## Chuyển giai đoạn

Đếm trực tiếp `Status`, `Blocked by`, `User story` và ô gốc trong 55 tệp. **7 done** (01, 02, 51–55), **42 ready-for-agent**, **6 needs-info** (12, 13, 14, 40, 41, 50). Các trạng thái khác bằng 0. Đối chiếu 119 story liên tục trong spec, 246 tiêu chí (216 + 30, có 40 ô đã đánh dấu), 102 cạnh cứng (95 + 7), sắp xếp topo đủ 55 đỉnh. Giữ nguyên bản đồ UI/Backend/Integration/Acceptance, ô gốc, các nhãn quyết định, Comments cũ và báo cáo audit tại mốc lịch sử.

Sau khi đóng UI First, lấy các ticket `ready-for-agent` có toàn bộ `Blocked by` đã `done`. Tám ticket thỏa DAG. Điều kiện bắt đầu và khả năng nghiệm thu thực tế khác nhau.

| Ticket | Chờ | Đầu vào và giới hạn |
|---|---|---|
| 03 · Adapter model local | 02 | Có thể bắt đầu adapter với bộ giả lập. Thấy Ollama CLI và manifest `qwen3.5:4b` cục bộ. Chưa chọn model, gọi endpoint, xác minh trọng số, giấy phép hoặc tài nguyên Colab. Cần model thật để nghiệm thu. |
| 04 · Đối soát, nối lại và dừng lượt | 02 | Đã có REST/SSE, PostgreSQL và ca mất 201/202. Đề xuất ưu tiên để hoàn thiện phục hồi lượt hỏi. |
| 05 · CI lượt hỏi | 02 | Bộ test và build chạy cục bộ, GitHub Actions bật ở repo. Chưa chạy workflow từ nhánh này. |
| 06 · Tiếp nhận snapshot thử | 01 | Có Docker và PostgreSQL để bắt đầu với fixture cô lập. Không yêu cầu dataset thật. Chưa chạy Builder. |
| 15 · Quyết định khi thiếu dữ kiện hoặc nguồn | Không | Có thể bắt đầu logic và ca kiểm độc lập bằng fixture. |
| 29 · Tài khoản, quyền và phiên | 01 | Có nền xác thực và hồ sơ. Ưu tiên cùng 04 cho các giới hạn phiên. Giao thức mới nếu có cần tác giả quyết định. |
| 30 · Hỏi đáp trên APK | 02 | Đủ DAG, chưa xác minh đủ công cụ kiểm APK. Có Java, không thấy `adb` hoặc `gradle` trên PATH, SDK trong biến môi trường hoặc đường dẫn mặc định. Chưa kiểm thiết bị. |
| 33 · Khai báo văn bản và lịch sử | 01 | Có xác thực, PostgreSQL và giao diện 53 làm căn cứ. Bắt đầu với dữ liệu thử theo phạm vi ticket. |

**Thứ tự đề xuất.** Ưu tiên 04 (vòng đời lượt hỏi) và 29 (phiên, quyền), phối hợp phần xác minh chủ, OpenAPI và kiểm tích hợp. 05 (CI) và 15 (quy tắc độc lập) có thể đi song song. Theo đường găng của tracker, bắt đầu sớm phần adapter của 03, chỉ nghiệm thu khi có model thử thật và bằng chứng nguồn. 06 và 33 có thể làm song song sau khi thống nhất phạm vi registry, kho tệp, migration và audit. 30 chờ SDK và thiết bị hoặc giả lập để kiểm APK. Không ticket nào trong tám ticket này yêu cầu dataset pháp lý thật hoặc LLM chính thức. Đây là đề xuất điều phối, không thay thứ tự phụ thuộc cứng.

**Kết luận.** Bản đã review đạt Gate. Việc merge bản nghiệm thu này vào `master` chính thức đóng UI First và cho phép chuyển sang Backend theo DAG. Đợt nghiệm thu không thay đổi trạng thái 03–50.
