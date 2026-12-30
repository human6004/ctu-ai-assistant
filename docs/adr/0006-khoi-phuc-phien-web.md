# ADR-0006 · Khôi phục trạng thái Web trong một lần đăng nhập

Tác giả duyệt D1 và E1 cho Ticket 29 ngày 22/12/2026. [Thiết kế và phương án đã cân nhắc](../../.scratch/ctu-ai-assistant-mvp/evidence/29/design.md). Không thay đổi nhãn các đề xuất ngoài quyết định này.

## Bối cảnh

Hai POST của 04 có thể đã ghi dù trình duyệt không nhận 201 hoặc 202. Đối soát cần đúng khóa ban đầu. Khi F5, trình duyệt mất RAM. D3 yêu cầu phục hồi trong cùng lần đăng nhập, kể cả khi refresh thay cả hai token. Một người có thể đăng nhập ở nhiều thiết bị.

## Quyết định

- PostgreSQL giữ mã UUID riêng cho từng phiên. Xoay token nguyên tử trên cùng dòng. Đăng nhập tạo dòng mới. Khi đổi vai trò, khóa hoặc đổi mật khẩu, xóa toàn bộ phiên của đích trong cùng giao dịch. Đăng xuất chỉ xóa phiên tương ứng.
- API nhận bí mật gốc ngẫu nhiên 32 byte riêng, không dùng khóa tin nhắn. Sau khi kiểm tra Bearer, đồng ý và cookie cùng phiên, API dẫn xuất 32 byte theo HKDF-SHA-256. Trường `info` ghép nhãn `ctu:web-session:v1:` với hai UUID nhị phân có độ dài cố định theo thứ tự chủ, phiên. Không lưu kết quả dẫn xuất trong DB. Phản hồi HTTPS có `Cache-Control: no-store`.
- Web nhập khóa không cho xuất qua Web Crypto. Dùng AES-256-GCM với IV 96 bit ngẫu nhiên mới mỗi lần. Dữ liệu xác thực gồm phiên bản, origin, UUID phiên và tên mục chứa loại cùng tham chiếu. Chỉ giữ khóa giải mã và bản rõ của khóa chống trùng trong RAM. Không truyền chúng qua BroadcastChannel hoặc history.
- IndexedDB lưu IV và bản mã dưới tiền tố băm theo phiên. Mỗi POST có một biên nhận chờ riêng chứa khóa, tham chiếu tạo hoặc đích và dấu so khớp câu hỏi khi gửi. Không lưu nháp, tin nhắn hoặc token. Dùng tham chiếu ngẫu nhiên cho ánh xạ hội thoại và trạng thái bộ lọc. Các tab có thể dùng chung kho mà không ghi đè toàn bộ danh sách.
- Chỉ POST sau khi giao dịch lưu bản mã hoàn tất. Nếu thất bại, giữ nháp trong RAM và yêu cầu gửi thủ công. Khi không biết kết quả, dùng GET đối soát. Mất quyền nhận khóa không ngăn đọc lịch sử từ API nếu vẫn đủ quyền. Thông tin lịch sử trình duyệt không cấp quyền đọc hội thoại.
- Web Lock theo phiên và đích tuần tự hóa ghi và dọn biên nhận, không giữ khóa này khi chờ POST Chat. Bước chuẩn bị trong khóa có thể phải đợi API cấp khóa phiên. Mục lịch sử gắn dấu băm của khóa ngẫu nhiên với dấu băm của phiên gửi. Không lưu khóa hay dấu băm câu hỏi trong lịch sử. Bỏ qua dấu chờ khác phiên. Khi rời Chat trước lúc ghi được dấu vào lịch sử, kho vẫn có một cờ mã hóa cùng giao dịch với biên nhận gửi. Cờ không chứa bản sao khóa hoặc nội dung. Hủy toàn bộ giao dịch kể cả khi lệnh ghi thứ hai ném lỗi đồng bộ. Nếu mất riêng một bản mã, vẫn đối soát được phần còn nguyên và chặn cấp khóa mới ở đích chưa rõ. Khi 202 về lúc mục lịch sử đã ẩn, sau khi các tab gửi đã xác nhận, kho chỉ cần giữ cờ xác nhận mã hóa cho dấu đó đến hết phiên.
- Giữ Web Locks cho thao tác xoay cookie. Thử lại sau 401 kiểm đúng lần đăng nhập. Khi mất phản hồi xoay cookie không thể phân biệt bản phát lại với trình duyệt bị gián đoạn. Giữ từ chối an toàn của Ticket 01. Giới hạn thời gian chờ của lần thử lại Chat trong khóa xoay phiên, gồm cả bắt tay SSE. Luồng SSE đã mở không chịu giới hạn bắt tay. Lỗi xác minh thuộc về cả phiên dù màn hình gọi đã đóng. Khi lỗi mạng hoặc 429 lúc tải lại, ẩn dữ liệu và giữ tham chiếu đục để người dùng chủ động xác minh lại. Với 401 khi refresh, yêu cầu đăng nhập lại.

## Hệ quả

Không phải cất khóa phiên đã bọc hoặc quản lý thêm bảng khóa. Mất hoặc thay bí mật gốc làm mất khả năng đọc các bản mã cũ. Nếu lộ bí mật cùng định danh thì phải coi các khóa tương ứng đã lộ. Bảo quản riêng với bản sao DB. Dọn kho khi biết phiên kết thúc chỉ là nỗ lực cục bộ, có thể còn bản mã nếu kho bị chặn hoặc tab đã đóng. Máy chủ không thể thu hồi dữ liệu đã gửi cho tab offline, xóa vật lý khóa trong RAM hay chống XSS bằng cơ chế này.
