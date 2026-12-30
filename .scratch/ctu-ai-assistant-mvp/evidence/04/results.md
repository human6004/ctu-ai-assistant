# Ticket 04 · Bằng chứng kiểm thử

Mốc gốc `aedc71eb0e3fbf003012407d8aa52d0c6f9b9d34` sau PR #9. Nhánh `codex/backend-04-run-lifecycle`, worktree riêng. Xem [baseline](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/evidence/04/baseline.md), [kế hoạch](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/evidence/04/plan.md), [hợp đồng được duyệt](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/docs/API_DESIGN.md#42-vòng-đời-một-lượt-hỏi) và [ảnh 390 × 844 sau Dừng và F5](04-stopped.png).

## Phạm vi

Seam 1 chạy qua HTTPS, Caddy, REST/SSE, FastAPI, LangGraph và PostgreSQL 17.11. Hai HTTP client độc lập có thể dùng cùng phiên hoặc phiên khác chủ. Chỉ thay `ChatModelPort` bằng [Script](../../../../tests/fakes/service.py). Bộ đếm lấy số dòng cố định call, cancel, late trong log container thử theo chênh lệch trước và sau ca. Không ghi nội dung câu hỏi hay khóa vào bộ đếm. Đo POST trình duyệt theo method và đường dẫn tạo, gửi riêng, loại refresh. Không suy số lần chạy model từ số kết nối SSE.

Mặc định demo là một worker API, một lượt chạy, bốn lượt đợi, 30 giây chờ, giữ sự kiện thêm 30 giây sau khi kết thúc. Testcontainers rút chờ còn 8 giây và giữ đệm 2 giây. Không phải phép đo SLA. Có thể cấu hình qua [README](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/README.md#kiểm-thử-ticket-02-và-04).

## Năm tiêu chí gốc

Các tên ca dưới đây trỏ tới [test_conversations.py](../../../../tests/api/test_conversations.py), [chat.spec.ts](../../../../client/tests/chat.spec.ts) và [mobile.spec.ts](../../../../client/tests/mobile.spec.ts).

| Tiêu chí | Phép kiểm và quan sát |
| --- | --- |
| 1 · NFR-PF-02 | `queue_cancellation_full_timeout_and_release` giữ một lượt, bốn chờ, lượt khác nhận 202 và kết quả bận. Hủy bốn lượt chờ, chờ quá hạn một lượt khác, tổng vẫn chỉ một lần gọi. Hủy lượt chạy rồi lượt tiếp theo hoàn thành, bộ đếm tăng đúng một. `queued_cancel_committing_during_slot_release` khóa hàng PostgreSQL khi hủy và nhả slot. Không gọi model cho lượt đang hủy. 429 và Retry-After kiểm riêng trong [Identity](../../../../tests/api/test_identity.py). |
| 2 · Chống trùng | `concurrent_creation_returns_original_receipt` có hai POST tạo, một hội thoại, cùng 201 kể cả sau khi cập nhật. `two_sends_one_model_cancel_and_ignore_late_answer` có hai POST gửi đồng thời, một run, một tin người dùng, một lần gọi. Payload khác trả 409. Gửi lại sau hủy giữ nguyên run. `same_key_racing_between_creation_and_send` chỉ cho một trong hai thao tác cùng khóa thành công. `reconcile_records_only_committed_owned_transactions` kiểm chủ, thao tác, đích, khóa trùng giữa hai tài khoản và log. |
| 3 · Mất mạng | `live_replay_across_tabs_no_gap_no_duplicate` ngắt sau hai ID. Phần phát tiếp trùng khớp phần sau hai sự kiện đầu của luồng đầy đủ. Một lần gọi model. `slow_generation_is_live_through_the_proxy_and_serial_per_thread` kiểm heartbeat, ngắt người đọc và thứ tự cùng thread. Chromium ngắt luồng thật, kiểm header `Last-Event-ID: 2`, hai bài và một POST tin. |
| 4 · Lịch sử | `short_lived_stream_keeps_the_saved_result` nhận 410 và cùng bản lưu sau hết đệm. `restart_interrupts_only_orphans_keeps_history` dừng đột ngột rồi khởi động lại container API. Hai lượt đang xử lý và đang chờ thành interrupted, giữ câu đã hoàn tất, không thêm tin hoặc lần suy luận. `rollback_does_not_create_receipt` kiểm lỗi ghi của cả hai POST. `failed_run_is_reconciled_even_if_the_next_read_is_not_found` kiểm đọc 404 và hủy sau lỗi. Không có trích dẫn thật trong luồng 02. Không tạo trích dẫn giả để nghiệm thu. |
| 5 · Dừng | Hủy lặp, sau hoàn tất, khác chủ, tín hiệu tới adapter và kết quả đến muộn đã kiểm ở ca hai client. `cancel_vs_commit_only_one_result` dùng trigger PostgreSQL giữ giao dịch ghi, kiểm đúng một sự kiện cuối và số tin tương ứng. Hủy lưu cancelled, status rỗng. Web và Mobile kiểm Dừng thật, F5, GET chậm, SSE treo và lần lượt hai câu đã lưu. |

## TDD và các lần sửa

- Tạo đồng thời từng trả hai ID. Sau migration 003, khóa giao dịch theo chủ và bản băm cùng chỉ mục duy nhất, trả một biên nhận. GET đối soát ban đầu 404, sau đó trả recorded hoặc unknown theo giao dịch đã commit.
- `read_receipts_during_and_after_commit_without_post_replay` bỏ cả hai body phản hồi. Giữ khóa bảng PostgreSQL chặn INSERT câu hỏi giữa giao dịch. GET trong lúc ghi trả unknown, 0 tin và 0 lần gọi. Mở khóa, GET trả đúng ID. Tổng 1 POST tạo, 1 POST gửi, 1 hội thoại, 1 run, 1 tin hỏi, 1 tin trả lời và 1 lần gọi. Lặp GET vẫn cùng kết quả.
- Mất hẳn 201/202 trước và sau ghi, GET lỗi rồi thử đọc. Mỗi ca chỉ một POST tạo. Mất 201 có 0 POST tin, mất 202 có 1 POST tin. Khóa tách biệt và không có trong URL, history.state hoặc Web Storage. Cửa sổ 100 hội thoại không cản đối soát theo khóa. Không tự gửi câu đầu sau khi tìm lại hội thoại trống.
- Bản đầu ghi mốc tiến trình hàng đợi vào khoảng 8.006 ms của 8.009 ms. Đã đo tại lúc phát progress đầu, giữ khi hủy, để trống khi đầy không phát. Bản đầu có thể ghi cancelled sau lỗi lưu đã phát error. Đã kiểm cả POST hủy trước lần đọc đầu. Hai ca bổ sung về nhả slot khi hủy và đua hai thao tác được thêm sau bản sửa để chống hồi quy.
- Bản thử đầu trượt 3/164 ca trình duyệt. Một ca gửi lại trước lúc ô nhập sẵn sàng. Hai ca USER chạy trùng thử nghiệm cố ý giữ adapter trên cùng stack. Đã xử lý thời điểm mở lại ô nhập, chạy bộ cuối riêng. Các lượt dừng để thay bản dựng không tính vào kết quả.
- Có lần trượt 1/176 ca vì GET danh sách bị giữ làm chậm cảnh báo mất 202 ở [user.spec.ts](../../../../client/tests/user.spec.ts). Tách tải danh sách khỏi trạng thái gửi. Sau đó tái hiện 2/2 ca lỗi khi mất 202 lần nữa hoặc GET đối soát lỗi trong lúc GET danh sách chờ. Giữ GET danh sách độc lập cho tới khi có lần đọc danh sách mới hoặc rời phiên. Cả 10/10 ca liên quan đã đạt, review Spec đã xác minh bản sửa.
- Qua review, tái hiện đỏ khi mất khóa gửi sau Back/Forward, F5 chọn nhầm lượt, GET chậm vẫn cho gửi, SSE treo sau hủy, retry 401 nhả khóa sớm, unknown xóa lịch sử, hai lượt liên tiếp và nhiều khóa. Kiểm lại 7/7 ca điều hướng và đối soát. Hai biến thể lỗi cuối từ 1/3 lên 3/3 khi gắn trạng thái gửi đúng đích và giữ cảnh báo độc lập với lỗi GET. Không cộng lượt chạy riêng vào tổng bộ hồi quy.

## Standards

Review độc lập đọc diff và file mới. Sáu P2 ban đầu liên quan ghi lỗi khi hủy, khôi phục chậm, bỏ lượt sau, mất lịch sử, F5 gắn sai lượt và thời điểm tiến trình. Đã sửa. Các vòng sau kiểm nhiều khóa, 202 muộn ngoài trang hiện tại, hai ID đang chạy khi có một khóa chưa rõ và GET run lỗi. Giữ ID đã đối soát trong RAM đến khi đọc trạng thái cuối. Đã gom sự kiện kết thúc, đọc bản lưu và kiểm cảnh báo dùng chung theo góp ý trùng mã. Lần rà tĩnh cuối xác nhận đã xử lý P2 về cảnh báo.

## Spec

Review độc lập phát hiện một Major giữa commit hủy và nhả slot, sáu P2 về thời hạn, F5, khóa thử lại, GET cũ, Dừng khi SSE treo và retry 401. Đã đồng bộ chuyển trạng thái từng lượt, kiểm lại hạn chờ trước suy luận, đọc trạng thái từ REST sau Dừng và giữ khóa trong lần thử xác thực. Đã thêm ca đổi chủ khi 201 chờ. Các vòng sau kiểm hai khóa, mất GET sau đối soát và Forward về B trong khi A đang gửi. Lần rà tĩnh cuối xác nhận đã xử lý P2 về đích gửi. Các phép chạy động do agent chính thực hiện.

## Ranh giới tích hợp

- E1–E2 kiểm 201 muộn qua nhiều tuyến và F5. E4 kiểm Back trước 201, mất 202, lỗi danh sách, Forward về đúng hội thoại. E3, E5, E6 kiểm đổi người, đăng xuất, thu hồi từ tab khác, các trường lọc riêng tư. E7 kiểm cặp khuyết hoặc khác run trên phản hồi GET mô phỏng của 52. API kiểm cửa sổ 200 tin thật. Phân trang đủ cặp và gửi phản hồi thật thuộc 22/28.
- Sau 29 cần kiểm cùng login_session_id khi refresh, phục hồi khóa an toàn qua F5, thu hồi khi đăng xuất, đổi tài khoản hoặc đăng nhập mới cùng chủ, đa tab và năm trường lọc. Hiện F5 không khôi phục khóa đối soát đã mất. Chỉ đọc theo đích đã biết và giữ trạng thái chưa xác nhận. Giữ nguyên follow-up 01 về mất cookie khi xoay phiên.
- Chỉ nghiệm thu chức năng 04. Không suy ra nghiệm thu toàn hệ thống, model chính thức, trích dẫn nguồn thật, APK, đồng bộ hai thiết bị hoặc khôi phục đầy đủ theo phiên.

## Kiểm tra trước vòng review độc lập cuối

- `uv lock --check`, `uv run --frozen ruff check src tests`, `uv run --frozen ruff format --check src tests`, `uv run --frozen mypy src tests` đạt. 14 tệp Python.
- `uv run --frozen pytest -q` đạt **67/67** trong 105,61 giây. Mốc gốc 54/54.
- Xuất OpenAPI, `npm --prefix client run generate`, TypeScript và Vite production đạt. Ba tệp Node unit đạt **19/19**. Vite có hai cảnh báo MODULE_LEVEL_DIRECTIVE của lucide-react như baseline.
- npm audit đầy đủ và bỏ dev đều 0. Đã nâng riêng override semver lên 7.8.6 sau ba mục moderate trong phụ thuộc công cụ sinh SDK ở baseline.
- `docker compose config --quiet` đạt cho cả cấu hình gốc và override thử. Compose thử riêng dùng 9443. Chromium một worker. Cấu hình preview 600/IP và 60/tài khoản mỗi 60 giây theo script gốc. Giữ 120/IP và 60/tài khoản cho bản production.
- Compose preview, `npm --prefix client test`, **178/178** trong 7,4 phút. Admin 19, Chat 29, Identity 16, Legal 20, Mobile 14, Shell 5, User 75. Bao gồm 156 ca gốc và 22 ca mới. Ca admin từng trượt ở baseline đã đạt trong bộ cuối, không thay assertion admin.
- Compose production, `npm --prefix client test -- shell.spec.ts production04.spec.ts`, **5/5 Shell + 2/2 bổ sung** trong 21,9 giây. Không gắn adapter thử. Đã đọc lại 120, 60, 60 từ container. Web bỏ qua tham số ép preview Mobile. Cầu nối Mobile mô phỏng vẫn là Mobile dù query yêu cầu Web. Cả hai chỉ tải một JS, không hiển thị dữ liệu mẫu ở bốn khu vực.
- So sánh SHA-256 theo từng đường dẫn giữa `client/dist` và `/srv` Docker khớp **23/23**. SHA-256 trên chuỗi nối tên đường dẫn UTF-8 và 32 byte băm từng tệp theo thứ tự tên là `015fba6c3e9491a11c1b5325763a245fae68d4543cccca4426d1a5d39efb1efb`. Một JS `assets/index-BWCJKOzB.js`. Không map, JSON hoặc chunk sample. Quét HTML, CSS và JS không có 45 dấu hiệu mẫu đối chiếu từ năm tệp sample và nhãn preview, gồm CC-04, PH-101, GR-06, VITE_UI_PREVIEW, tên tệp giả và email thử.
- Trên cùng cấu hình production, chạy riêng bốn biến thể mất 201/202 và năm ca E1–E4, E6 của USER. **9/9** trong 18,9 giây. Đợi sang cửa sổ quota mới, giữ nguyên hạn mức. Không cộng lặp vào 178. Đã gỡ project thử, volume, image và bí mật thử. Stack có sẵn ở 8443 vẫn healthy.
- `git diff --check` đạt. Không commit, push, tạo PR, merge hoặc deploy.

**Functional Acceptance 04 đạt 5/5** trên phạm vi đã duyệt, gồm cả hai POST và GET đối soát. Không còn Blocking, Major hay P2 đã biết trong phạm vi 04. Xem giới hạn tích hợp ở trên.

## Nghiệm thu độc lập trước merge

Hai reviewer đọc riêng diff từ `aedc71e`, gồm 25 tệp tracked và 7 tệp mới trước sửa. Bản sau sửa thêm xử lý ngày trong Lịch sử và checklist bàn giao trong Comments của 29. Đối chiếu tự động cả năm tiêu chí 04 và bốn tiêu chí 29 với master, bỏ qua dấu chọn. Nội dung giữ nguyên. Ticket 03 còn `ready-for-agent`, chưa có model local để chạy hồi quy.

### Standards

Ba P2 ban đầu và một lỗi hiển thị nhỏ. Reviewer tái hiện trên Chromium với API mô phỏng. Vòng sau bắt thêm tình huống hủy trước lúc tác vụ được chạy và kiểm cả hai thứ tự F5. Đã kiểm lại các bản sửa, không còn P2 đã biết.

- Sau mất 202, mở lại từ Gần đây rồi F5 hoặc F5 rồi mở lại đều giữ cảnh báo. Tab chưa xác định giao dịch không bám vào lượt đang chạy của tab khác. Chỉ cờ cảnh báo đi cùng mục lịch sử, không lưu khóa chống trùng.
- Gửi thủ công lại câu cũ với cùng khóa không đưa câu ấy xuống cuối hoặc phát lại SSE của lượt đã xong. Đã thử khi có lượt mới hơn và khi đổi hội thoại trước 202.
- Đối soát 201 thành công vẫn báo tab này chưa gửi câu hỏi dù tab khác đã gửi trước. Khi chưa có thời điểm cập nhật, Lịch sử ẩn ngày trống.
- Nếu tín hiệu hủy đến sau khi lập lịch nhưng trước khi vào `dispatch`, lượt đã đóng không chiếm chỗ trong hàng đợi.

### Spec Compliance

Bốn P2 ban đầu, trong đó hai lỗi giao diện trùng Standards. Reviewer đã kiểm lại bản sửa và quy ước SSE của 02. Không còn P2 đã biết.

- Giữ luồng theo ID trước khi giao dịch có thể hiển thị với GET đối soát. Bỏ luồng tạm nếu giao dịch lỗi hoặc trả ID cũ. Kiểm với PostgreSQL thật, chặn hàm ghi sau commit trước khi trả cho tác vụ gửi. Trước sửa, hủy trả `running`. Sau sửa trả `cancelled`. Kiểm thêm hủy khi kín slot ngay trước lần chạy đầu của tác vụ.
- Khi thử lại POST sau 401, tiếp tục giữ Web Lock theo 01. Lần đầu với token đã xác minh đúng chủ không phải đợi POST chậm. Hạn chờ riêng 10 giây cho lần thử lại giúp tab cần refresh không kẹt vô hạn. Kiểm GET ở hội thoại cũ và F5 ở tab khác khi giữ POST.
- Theo [02, mục N1](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/02-hoi-dap-dau-tien.md), mốc SSE hợp lệ gồm 1–9 chữ số ASCII. Đã thử mốc có số 0 ở đầu, vượt cuối đệm, sai định dạng, 10 và 5.000 ký tự. Giữ quy tắc phát từ đầu với mốc sai định dạng.
- Tạo DB theo 001–002 với hai hội thoại cũ của cùng chủ, một lượt đã hoàn tất và dữ liệu tin nhắn. Chạy bootstrap có 003 hai lần. Cột mới của dữ liệu cũ vẫn null, giữ ID hội thoại, trạng thái, bản băm khóa và từng byte nội dung đã lưu.

### Kiểm thử lại

- `uv lock --check`, đồng bộ Python 3.12 theo lock, Ruff lint và format, mypy đạt. Pytest **68/68** trong 108,58 giây, gồm Identity 18 và Conversations 50.
- npm ci, xuất OpenAPI, sinh SDK, TypeScript và build Vite production đạt. Node **19/19**, không skip. npm audit đầy đủ và bỏ dev đều 0. Còn hai cảnh báo directive của lucide-react như baseline.
- Đối chiếu SHA-256 của `client/dist` với image proxy production **23/23**. Cùng cách tính ở trên, mã tổng là `9f58af7db556bd9dfb4092ea37f2700dfc7c67c20adf70e06a69458d3c2bbe1b`. Một JS `assets/index-tol2Ckyc.js`. Không map, JSON hay chunk sample. Không có 59 dấu hiệu mẫu từ năm tệp fixture và nhãn preview trong HTML, CSS, JS.
- Ảnh sau Dừng và F5 trùng SHA-256 với lần chạy lại. PNG chỉ chứa IHDR, IDAT và IEND. Đã kiểm trực quan. Không thấy khóa, token, tài khoản thật hoặc dữ liệu riêng trong bằng chứng. Mẫu URL có thông tin đăng nhập duy nhất là ca từ chối tên miền `.example` có sẵn của 55.
- Preview Compose 9443 dùng adapter thử và đúng biến của `test-web.ps1`. Playwright một worker **182/182** trong 7,8 phút. Admin 19, Chat 33, Identity 16, Legal 20, Mobile 14, Shell 5 và User 75. Chạy riêng thêm **1/1** ca Chat chuyển trang trong lúc đợi 202 thử lại. Không bỏ test. Kiểm Dừng thật thay cho nút mẫu bị vô hiệu hóa. Khi mất 201 sau commit, kiểm GET đối soát khôi phục đúng hội thoại và đếm một POST tạo.
- Production Compose thử mới, không override adapter. Đọc lại 120/IP, 60/tài khoản trong 60 giây. **5/5** Shell và **2/2** kênh Web/Mobile trong 20,9 giây. Sang cửa sổ hạn mức mới, **9/9** ca mất phản hồi tạo/gửi và các biến thể Review52 E1 E2, Race52 E4, Guard52 E3 E6 trong 19,1 giây. Không cộng các lượt production vào preview.
- Không tìm thấy bốn giá trị bí mật ngẫu nhiên trong các tệp thay đổi, bản build, cấu hình Compose, log, metadata và lịch sử image production thử. Xem [checklist sau 29](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/29-cap-va-quan-ly-tai-khoan.md#comments).
