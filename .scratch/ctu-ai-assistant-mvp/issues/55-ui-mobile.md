# 55: Giao diện Mobile

Status: ready-for-agent

Blocked by: 51, 52

Giai đoạn: UI First · [Quy ước UI-only](../README.md#ui-only)

User story: 2–5, 41, 42, 44–46, 63, 70, 87

## Mục tiêu

Trên điện thoại, người dùng có thể soạn câu hỏi, đọc hội thoại, tra cứu và mở căn cứ mà không bị bàn phím hoặc vùng khuyết màn hình che thao tác.

## Phạm vi

Chuẩn bị giao diện React + TypeScript dùng chung cho Web và WebView Android qua Capacitor theo [TECH_STACK §6–7](../../../docs/TECH_STACK.md). Tái sử dụng khung [51](51-khung-ung-dung-va-dieu-huong.md), màn hình và fixture [52](52-ui-user.md), chat [02](02-hoi-dap-dau-tien.md). Phân biệt kênh Mobile với cửa sổ Web thu hẹp.

## Thành phần giao diện

- Điều hướng màn hình nhỏ, danh sách hội thoại, lối vào tài khoản, tiêu đề, luồng tin nhắn và tiến trình.
- Ô soạn câu hỏi (composer), nút gửi và vùng cuộn. Tận dụng ngăn kéo, ô nhập tự giãn, `dvh` và safe area trong [chat.css](../../../client/src/chat/chat.css).
- Bộ lọc, kết quả, chi tiết văn bản, thẻ trích dẫn, màn hình đọc nguyên văn và thao tác quay lại.

## Tiêu chí nghiệm thu

- [ ] Trên giao diện Mobile, cả ba vai trò vào được hỏi đáp, lịch sử, tra cứu và tài khoản. Không hiện khu vực pháp chế hoặc quản trị. Thu hẹp cửa sổ Web vẫn giữ điều hướng Web theo vai trò.
- [ ] Mở và đóng danh sách bằng thao tác chạm, chọn hội thoại cũ, bắt đầu hội thoại mới và tải lại đúng hội thoại đã chọn. Tiêu đề dài và tin nhắn dài không làm trang cuộn ngang.
- [ ] Nhập tiếng Việt nhiều dòng, không gửi khi đang ghép dấu. Ô nhập tự giãn có giới hạn, vẫn cuộn được nội dung. Khi bàn phím mở, đóng hoặc đổi hướng, không mất bản nháp. Ô nhập, nút gửi và tin cuối khi cuộn xuống đáy không bị che bởi bàn phím hay safe area.
- [ ] Gửi một câu hỏi qua luồng 02 chỉ tạo một lượt. Thấy tiến trình, đọc được kết quả và xử lý mất kết nối bằng tải lại lịch sử. Không tự gửi lại hoặc thay kết quả bằng dữ liệu mẫu.
- [ ] Tìm văn bản mẫu, mở chi tiết rồi quay lại đúng bộ lọc. Chạm trích dẫn mẫu mở đúng nguyên văn và phiên bản, quay lại đúng vị trí đọc trong hội thoại. Phân biệt đang tải, trống, lỗi và thiếu nguồn.
- [ ] Kiểm ở 320 × 640, 390 × 844 và 844 × 390. Chạm được nút mở menu, quay lại, gửi và đóng màn hình chi tiết. Không có nội dung chồng lấn hoặc thao tác nằm ngoài vùng nhìn thấy.

## Seam kiểm thử

Kiểm trên trình duyệt bằng chế độ cảm ứng và các kích thước trên. Mô phỏng vùng nhìn thấy thu hẹp khi bật bàn phím và khoảng chừa mép khác 0. Dùng [chat.spec.ts](../../../client/tests/chat.spec.ts) để hồi quy Seam 1 của 02. Thử tra cứu bằng fixture riêng của 52. Ghi rõ phần mô phỏng trong Comments, tách khỏi bằng chứng trên thiết bị Android.

## Ngoài phạm vi

Không tạo ứng dụng hay luồng chat riêng. Đóng gói APK, cấu hình địa chỉ Backend, plugin Capacitor và lưu token native thuộc [30](30-hoi-dap-tren-apk.md). Đồng bộ Web–Android thật thuộc [39](39-dong-bo-web-android.md). Không thay phiên Web hay tích hợp nguồn thật.

## Comments
