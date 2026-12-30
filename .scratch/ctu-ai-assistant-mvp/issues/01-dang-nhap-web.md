# 01: Đăng nhập Web bằng tài khoản cấp sẵn và quản lý phiên

Status: done

Blocked by: None

Giai đoạn: P1

User story: 1, 58, 59, 63, 64, 88, 117

**Mục tiêu.** Khởi động hệ thống trên laptop và dùng tài khoản ADMIN đầu tiên để đăng nhập, xem hồ sơ, đổi mật khẩu rồi đăng xuất.

**Phạm vi.** FR-US-01, C-03, G-01. Compose trên Windows/WSL 2 gồm proxy TLS, Web React + TypeScript/Vite, Python/FastAPI và PostgreSQL. Thêm dịch vụ khác khi có luồng sử dụng. Tài khoản ba vai trò trong test được cấp sẵn. Quản lý người dùng trên Web ở 29.

**Chủ trì và giao diện.** `identity` phục vụ xác thực và `/me` qua Public API. `app`, `account` và `transport` dùng client sinh từ OpenAPI. Theo SECURITY §2, Argon2id, access token ngắn hạn trong bộ nhớ, refresh token băm, xoay vòng và cookie `HttpOnly`, `Secure`, `SameSite` chống CSRF là PROPOSED.

**Seam kiểm thử.** Seam 1. Gọi HTTP với PostgreSQL thật qua testcontainers, hai tài khoản và cookie độc lập. Thử trên Web qua proxy.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 01 đăng nhập, 51 lối vào, 52 Tài khoản |
| Backend/Domain Owner | 01 phiên Web |
| Integration Owner | 01 đăng nhập → app |
| Acceptance Owner | 01 · S1 + Web, phiên cũ bị từ chối |
| Dữ liệu và điều kiện kiểm | Nền · tài khoản và phiên thử. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Không có ticket chặn trực tiếp.
- Ticket phụ thuộc trực tiếp gồm [02](02-hoi-dap-dau-tien.md), [06](06-kiem-tra-snapshot-thu.md), [29](29-cap-va-quan-ly-tai-khoan.md), [33](33-khai-bao-van-ban.md), [51](51-khung-ung-dung-va-dieu-huong.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [51](51-khung-ung-dung-va-dieu-huong.md), [52](52-ui-user.md), [55](55-ui-mobile.md).

Giữ bằng chứng xác thực hiện tại. Phân biệt refresh với lần đăng nhập mới, cấp lại và thu hồi quyền nhận khóa thuộc 29.

## Tiêu chí nghiệm thu

- [x] Cài lần đầu có ADMIN, chạy lại không cấp trùng hay đặt lại mật khẩu. Không có tự đăng ký. Chỉ proxy tiếp nhận client. Bí mật ngoài Git, image và log.
- [x] Đăng nhập lần đầu thấy mục đích, loại dữ liệu, thời hạn, quyền xem/xuất/xóa. Chỉ ghi `terms_accepted_at` khi chấp nhận, tải lại giữ kết quả. Câu chữ TBD.
- [x] Đổi mật khẩu thành công, mật khẩu cũ hết tác dụng. Làm mới phiên hợp lệ, từ chối token cũ đã xoay hoặc bị thu hồi sau đăng xuất. Yêu cầu giả chủ sở hữu, thiếu xác thực hoặc CSRF không đổi hồ sơ.
- [x] Thử sai lặp lại bị giới hạn và khóa tạm theo cấu hình PROPOSED. Ghi audit thành công/thất bại cho đăng nhập và đổi mật khẩu, gồm người, thời điểm, hành động, đối tượng, kết quả, `request_id`.
- [x] Áp dụng quy ước PROPOSED ở API_DESIGN §2 cho các lát sau, gồm `/api/v1`, JSON UTF-8, thời gian có múi giờ, lỗi RFC 9457 và `request_id`. Quá hạn mức IP/tài khoản trả `429` kèm `Retry-After`.

## Comments

### 12/12/2026 · Bắt đầu triển khai

- Seam 1 đã chốt trong spec. Dùng `tests/api/test_identity.py` gọi HTTP trên PostgreSQL testcontainers với ba vai trò, cookie riêng. Kiểm đăng nhập → hồ sơ → đồng ý → đổi mật khẩu → xoay và thu hồi phiên. Thử thiếu xác thực, giả chủ sở hữu, CSRF, token cũ, sai lặp lại, vượt hạn mức và lỗi định dạng.
- Đối soát audit theo `request_id` trong môi trường thử riêng. Không mở API xem audit của ticket 38.
- Sinh client từ OpenAPI, thử bằng Chromium qua proxy TLS trên máy tính, tablet và điện thoại. Khởi động lại để kiểm ADMIN, mật khẩu và thời điểm chấp nhận. Giữ nguyên nhãn PROPOSED và TBD.

### 12/12/2026 · Nghiệm thu ticket 01

**Kết quả.** Đạt 5/5 tiêu chí. Kiểm trên Windows với Docker Desktop Linux, PostgreSQL 17.11 và Chromium chạy nền. Chỉ dùng tài khoản giả lập trong môi trường thử riêng. [Hướng dẫn chạy và kiểm thử](../../../README.md#chạy-web-trên-windows).

- **Khởi tạo và bí mật.** Caddy phục vụ bản build Vite, chỉ công bố `127.0.0.1:9443` trong lần thử. Mặc định dùng 8443. Kiểm HTTPS với CA của stack thử bằng Python, nhận HTTP 200. Chạy lại Compose sau đổi mật khẩu vẫn đúng một ADMIN, giữ nguyên ID, bản băm và mốc đồng ý. API dùng role PostgreSQL riêng, thiếu đường tự đăng ký. Đã kiểm quy tắc loại bí mật khỏi Git và Docker build context. Không tìm thấy ba giá trị secret thử trong log Compose, lịch sử hai image và metadata container API.
- **HTTP.** `uv run pytest -q` đạt 12/12 trong 10,42 giây. [Ca kiểm thử](../../../tests/api/test_identity.py) dùng PostgreSQL testcontainers thật, ADMIN, USER và LEGAL_OFFICER. Kiểm cách ly, từ chối giả chủ, thiếu xác thực, sai nguồn hoặc thiếu header CSRF, chỉ ghi nhận đồng ý rõ ràng, giữ mốc khi gửi lại. Kiểm thay mật khẩu, thu hồi mọi phiên, xoay refresh cookie, từ chối phát lại và ngăn tab cũ đăng xuất tài khoản khác.
- **Giới hạn và audit.** Thử ngưỡng 2 lần và khóa 2 giây, đăng nhập lại được sau khi hết hạn. Thử cấu hình mặc định qua proxy nhận lần lượt `401, 401, 401, 401, 429`, kèm `Retry-After: 300`. Kiểm hạn mức IP và tài khoản riêng. Đối soát bổ sung trên PostgreSQL thử khớp 4/4 sự kiện đăng nhập và đổi mật khẩu thành công/thất bại theo người, thời gian, hành động, đối tượng, kết quả và mã HTTP `X-Request-ID`. Không có email, mật khẩu hay token trong 4 sự kiện. Role API không có quyền UPDATE, DELETE, TRUNCATE audit. Mật khẩu băm Argon2id.
- **Hợp đồng.** OpenAPI sinh từ FastAPI. SDK TypeScript sinh bằng `@hey-api/openapi-ts`. Kiểm JSON UTF-8, thời gian có múi giờ, lỗi `application/problem+json` có `request_id` khớp header, kể cả lỗi proxy 413 và khi tạm dừng API thử để nhận 502.
- **Web.** `deploy/test-web.ps1` đạt 5/5 ca Playwright trong 6,9 giây sau khi khởi động. [Ca kiểm thử](../../../client/tests/identity.spec.ts) kiểm Tab, Enter, hiện/ẩn mật khẩu, chặn gửi lặp, lỗi kết nối, tải lại trước/sau đồng ý, đăng xuất, mật khẩu cũ/mới. Web Storage trống, JavaScript không đọc được refresh cookie. Kiểm kích thước 1440×900, 1024×768, 820×1180, 768×1024, 390×844 và 320×640. Đã xem lại ảnh, không tràn ngang. Đã dọn container, volume và bí mật thử.
- **Kiểm tra mã.** Ruff, mypy, TypeScript, sinh client, build Vite và Docker đạt. `npm audit` báo 0 lỗ hổng. Vite báo 2 cảnh báo `MODULE_LEVEL_DIRECTIVE` cho `use client` của lucide-react. Đã thử các biểu tượng và nút trong bản build thực tế. Đã rà riêng quy ước và spec, sửa lỗi phiên giữa các tab, trạng thái lỗi khôi phục, phản hồi proxy và cấu hình thử.

**Ảnh Chromium.** [Máy tính](../evidence/01/login-1440.png) · [Tablet](../evidence/01/login-820.png) · [Điện thoại](../evidence/01/login-390.png) · [Đang gửi](../evidence/01/loading.png) · [Sai mật khẩu](../evidence/01/login-error.png) · [Thông báo lần đầu](../evidence/01/notice.png) · [Hồ sơ](../evidence/01/profile.png) · [Đổi mật khẩu](../evidence/01/password.png).

**Nhận diện và giới hạn.** Đã đối chiếu từng byte [logo gốc CTU](https://www.ctu.edu.vn/images/branding/logo/CTU_logo.png) với tệp trong Web. [Tranh nền](../../../client/public/campus.webp) là minh họa tạo bằng ImageGen tích hợp theo [mô tả gốc](../evidence/01/campus-prompt.txt). [Design token](../../../client/src/app/tokens.css) dùng chung trong React. Kích thước tablet và điện thoại được mô phỏng bằng Chromium, chưa thử thiết bị Android thật. Câu chữ thông báo vẫn TBD. Thời hạn phiên, ngưỡng giới hạn và cơ chế bảo vệ ở SECURITY §2 vẫn PROPOSED. Chưa triển khai quản lý người dùng hay màn hình tra cứu audit.

### 12/12/2026 · Mở lại sau code review

Chuyển từ `done` về `in-progress` trên `codex/01-dang-nhap-web`. Kiểm tra lại 13 phát hiện ở bản `36d228c`. Dùng Seam 1 với PostgreSQL testcontainers và Chromium nền qua proxy Compose thử riêng. Giữ nguyên cơ chế xoay refresh token một lần. Không thay đổi quyết định CONFIRMED.

- **Tái hiện trước khi sửa.** Khi cookie đã đổi tài khoản, cả hai ca `/me` mất kết nối và trả 429 đều còn nút đồng ý của hồ sơ cũ. Tải đồng thời hai tab làm một tab mất hồ sơ. Tab khác chưa cập nhật khi đăng nhập, đăng xuất hoặc đổi mật khẩu. Lỗi tải hồ sơ sau đăng nhập lại hiện form đăng nhập. Chạy lặp ca đồng ý trên cùng ADMIN chỉ đạt 1/2.
- **Backend.** Đăng nhập sai gán chủ tài khoản làm người thực hiện. Đổi mật khẩu lỗi 422 có thể mất danh tính nếu scheme viết thường. Cấu hình ADMIN không hợp lệ lộ giá trị đầu vào trong lỗi. Hạn mức tài khoản bị hoàn lại khi giao dịch bị từ chối. Kiểm thử bổ sung phát hiện thiếu đối tượng audit khi email hợp lệ nhưng thiếu mật khẩu.
- **Giao diện.** Chromium đo viền mặc định 1,42:1 trên nền trắng. Khi bật giảm chuyển động, ô nhập và nút vẫn chuyển tiếp trong 160 ms.

### 12/12/2026 · Nghiệm thu lại sau sửa lỗi

Đối chiếu đủ 5 tiêu chí. Đã xử lý 8 phát hiện Standards và 5 phát hiện Spec. [Hướng dẫn kiểm thử](../../../README.md#kiểm-thử-ticket-01) · [Quản lý phiên](../../../docs/SECURITY.md#2-xác-thực) · [Hạn mức API](../../../docs/API_DESIGN.md).

- **Phiên và cách ly.** [Web](../../../client/src/transport/session.ts) chỉ lưu access token sau khi xác minh email lúc đăng nhập hoặc ID chủ hồ sơ khi làm mới thao tác. Mất mạng hoặc 429 khi xác minh sẽ ẩn thông tin cũ. Thử lại với chủ khác bị chặn, tài khoản mới vẫn chưa đồng ý. Sau khi đăng nhập thành công mà chưa tải được hồ sơ, người dùng có thể thử lại mà không nhập lại mật khẩu.
- **Nhiều tab.** Web Locks bao trọn thao tác xoay cookie, xác minh và thử lại. Hai tab cùng tải đều vào đúng hồ sơ. Hai yêu cầu HTTP trực tiếp dùng chung refresh token chỉ có một lần 200, lần còn lại 401. Access token cũ bị từ chối. BroadcastChannel chỉ gửi tên sự kiện đăng nhập, đăng xuất hoặc đổi mật khẩu. Khi đổi tài khoản, các tab tự xác minh lại.
- **Audit và hạn mức.** [Kiểm thử tích hợp bổ trợ](../../../tests/api/test_identity.py) đối soát 7 sự kiện bằng `X-Request-ID`, gồm 422, sai mật khẩu và thành công. Tách người thực hiện khỏi đối tượng, dùng chung truy vấn phiên hợp lệ, che giá trị cấu hình lỗi. Từ chối đồng ý hoặc dùng lại mật khẩu hiện tại vẫn tính hạn mức. Chỉ endpoint đăng xuất miễn hạn mức tài khoản, vẫn kiểm CSRF và IP. Tab cần xác minh lại có thể gặp 429.
- **Đồng ý xử lý dữ liệu.** [Dependency backend](../../../src/ctu_assistant/backend/identity.py) kiểm hồ sơ đã xác thực cho mọi vai trò. Tuyến chỉ trong pytest trả 401 khi không có phiên, 403 khi chưa đồng ý và trả đúng ID sau khi đồng ý. Đổi tài khoản không kế thừa đồng ý. OpenAPI sản phẩm vẫn có 6 tuyến. Ticket 02 sẽ gắn `Depends(identity.require_consent)` cho REST và SSE hỏi đáp.
- **Giao diện.** Quy tắc mật khẩu dùng chung từ Python qua schema OpenAPI. Dọn font thừa và dùng lại design token. Viền thường, hover và focus trên nền trắng lần lượt đạt 3,11:1, 3,89:1 và 6,64:1. Khi giảm chuyển động, transition còn 0 giây. Giữ nguyên logo và hình nền. Đã xem ảnh Chromium và kiểm 6 kích thước từ 320 đến 1440 px. [Đăng nhập sau sửa](../evidence/01/login-390-review.png) · [Thử tải lại hồ sơ](../evidence/01/profile-retry.png).
- **Hồi quy.** `pytest -q --tb=short` đạt 18/18 trong 13,08 giây, chạy đảo thứ tự đạt 18/18. [Playwright](../../../client/tests/identity.spec.ts) trên Compose mới qua `deploy/test-web.ps1` với hạn mức mặc định đạt 13/13 trong 21,7 giây. Chạy từng nhóm từ cuối lên đầu đạt 13/13, `--repeat-each=2` đạt 26/26 trong 43,6 giây. Từng ca dùng tài khoản riêng. Trong các lượt lặp và đảo nhóm, nâng riêng hạn mức IP của stack thử lên 1.200/60 giây để tránh cộng dồn lưu lượng trên loopback.
- **Vận hành.** Ruff, kiểm định dạng, mypy, sinh SDK, TypeScript, Vite, Docker build và `git diff --check` đạt. `npm audit` báo 0 lỗ hổng. Xác minh CA của proxy thử nhận HTTPS 200. Không thấy ba bí mật thử trong log Compose và lịch sử image. Đã dọn môi trường thử.
- **Giới hạn.** Đã thử Chromium nền, chưa thử thiết bị Android thật. Trình duyệt thiếu Web Locks hoặc BroadcastChannel có thể không đồng bộ tức thời. Vite còn hai cảnh báo `MODULE_LEVEL_DIRECTIVE` của lucide-react. Chưa có API hỏi đáp trong phạm vi ticket này.

<a id="refresh-f5"></a>

### 14/12/2026 · F5 khi đang xoay refresh cookie · CÒN MỞ

Đánh giá follow-up từ 54 và 55 trên nền `876135c`. Giữ `done` cho 5 tiêu chí gốc. Lần này chỉ kiểm cơ chế từ chối an toàn và khả năng đăng nhập lại.

- **Tái hiện.** Chromium qua Compose riêng, giữ POST `/api/v1/auth/refresh` của trang cũ. Dùng ngữ cảnh HTTP độc lập chuyển đúng request đến API, nhận 200 và `Set-Cookie` nhưng không giao phản hồi cho trang. Xác nhận cookie trình duyệt chưa đổi và Web Lock đang được giữ. F5 lần nữa trả 401. Kỳ vọng tự giữ đăng nhập thất bại 6/6 lần, mỗi vai trò USER, LEGAL_OFFICER, ADMIN hai lần.
- **Nguyên nhân.** [identity.py](../../../src/ctu_assistant/backend/identity.py) tiêu thụ phiên cũ bằng `DELETE … RETURNING` và cấp phiên thay thế trong cùng giao dịch. Sau khi giao dịch hoàn tất, mất phản hồi khiến trình duyệt chỉ còn cookie đã tiêu thụ. [main.tsx](../../../client/src/app/main.tsx) khởi tạo lại, [session.ts](../../../client/src/transport/session.ts) gửi refresh và dừng tại 401 trước khi gọi `/me`. [Web Locks §2.6](https://www.w3.org/TR/web-locks/) mô tả việc nhả khóa khi trang bị dỡ. Khóa tuần tự hóa các tab còn hoạt động, không bảo đảm giao cookie sau khi trang bị hủy. Tab dùng cùng cookie cũ cũng có thể phải đăng nhập lại khi cần xác thực.
- **Đối chứng.** [identity.spec.ts](../../../client/tests/identity.spec.ts) kiểm cả ba vai trò, hai tab tải đồng thời và lỗi lấy hồ sơ. Sau 401 trang chỉ hiện đăng nhập, không gọi hồ sơ hoặc hội thoại, không hiện email cũ. Đăng nhập lại ngay rồi F5 bình thường đúng chủ. Nhóm năm ca chạy hai vòng đạt 10/10. Đợi danh sách đầu tiên của phiên hợp lệ hoàn tất trước khi đếm request trong cửa sổ lỗi. [test_identity.py](../../../tests/api/test_identity.py) kiểm CSRF, thu hồi, phát lại và hai lần refresh đồng thời chỉ có một lần thành công.
- **Đề xuất cho tác giả.** Giữ cơ chế dùng một lần, chấp nhận phải đăng nhập lại khi phản hồi đã mất. Phương án này giữ hợp đồng và chống phát lại, có chi phí gián đoạn thao tác. Nếu cần khôi phục tự động, cân nhắc thiết kế giao thức xác nhận xoay gắn với phiên và bằng chứng độc lập khi phân tích 29. Phải kiểm thêm thu hồi, nhiều tab, phản hồi muộn và đổi chủ. Chỉ cookie cũ không đủ phân biệt mất phản hồi với phát lại. Chưa duyệt phương án mới. Không đổi token, thời hạn, CSRF, Web Locks, HttpOnly hoặc cách lưu. Không đóng lỗi chỉ vì 401 an toàn.

Xem [bản tổng nghiệm thu UI First](../reviews/ui-first-final-acceptance.md).

### 14/12/2026 · Quyết định của tác giả về giới hạn khi F5

Tác giả chấp nhận việc phải đăng nhập lại nếu F5 sau khi server đã xoay refresh token nhưng trước khi trình duyệt nhận cookie mới. Giữ xoay token một lần, từ chối phát lại token cũ, giữ CSRF, cookie HttpOnly và Web Locks. Không thiết kế lại xác thực trong giai đoạn UI First.

**Giới hạn trải nghiệm đã được chấp nhận. Lỗi mất phiên chưa được sửa.** Giữ follow-up để đánh giá khả năng tự khôi phục phiên khi triển khai [Ticket 29](29-cap-va-quan-ly-tai-khoan.md). Quyết định này không cho phép dùng lại refresh token đã tiêu thụ.

### Tích hợp Ticket 29 · 22/12/2026

Giữ từ chối cookie đã tiêu thụ khi F5 làm mất kết quả refresh. Không thêm thời gian dung sai. Phiên hợp lệ giữ cùng mã qua rotation. Đăng nhập lại có mã mới. Xem [kết quả 29](../evidence/29/README.md) và [ADR-0006](../../../docs/adr/0006-khoi-phuc-phien-web.md).
