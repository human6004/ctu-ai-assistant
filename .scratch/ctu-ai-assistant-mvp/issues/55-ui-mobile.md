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

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 55 bố cục Mobile |
| Backend/Domain Owner | 01 và 02 có sẵn |
| Integration Owner | 30 APK, 39 liên thông |
| Acceptance Owner | 55 · Web cảm ứng + hồi quy S1, tách bằng chứng APK |
| Dữ liệu và điều kiện kiểm | UI · mô phỏng kênh và thao tác chạm, 01–02 khi có. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [51](51-khung-ung-dung-va-dieu-huong.md), [52](52-ui-user.md).
- Không có ticket phụ thuộc trực tiếp.
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [01](01-dang-nhap-web.md), [02](02-hoi-dap-dau-tien.md), [04](04-noi-lai-va-huy.md), [11](11-tra-truc-tiep-co-trich-dan.md), [19](19-hoi-lam-ro-va-tiep-tuc.md), [22](22-lich-su-va-xuat-hoi-thoai.md), [24](24-ghi-nho-va-xoa-giua-hoi-thoai.md), [25](25-xoa-hoi-thoai-va-checkpoint.md), [28](28-phan-hoi-va-tim-lai-can-cu.md), [29](29-cap-va-quan-ly-tai-khoan.md), [30](30-hoi-dap-tren-apk.md), [32](32-tra-cuu-va-mo-nguon.md), [39](39-dong-bo-web-android.md), [47](47-kiem-tra-quyen-va-an-toan.md), [50](50-doi-chieu-nghiep-vu-tren-tap-that.md).

51 đã done. 55 vẫn chờ 52 hoàn tất UI Acceptance sau khi xử lý P2. Giữ safe area, chạm, bàn phím, vị trí đọc và điều hướng cho toàn bộ trạng thái USER. Biểu mẫu địa chỉ chỉ là đề xuất nếu cần. 30 quyết định cấu hình thực tế và kiểm APK, 39 kiểm liên thông.

### Phạm vi UI đã duyệt

| Nhóm | Màn hình và tương tác | Tích hợp sau UI |
|---|---|---|
| Kênh và điều hướng | Cả ba vai trò vào được Chat, Lịch sử, Tra cứu và Tài khoản trên Mobile. Không hiện pháp chế và quản trị. Web hẹp vẫn theo quyền Web. Kiểm mở drawer, chọn hội thoại, quay lại và tải lại. | 30 xác định kênh và đóng gói APK. 39 kiểm cùng tài khoản hai chiều. |
| Ô nhập, bàn phím và vùng đọc | Tiếng Việt nhiều dòng, không gửi khi đang ghép dấu. Thử đang tạo, đang gửi, chờ, mất mạng, chưa xác nhận, tải lại, làm rõ và thao tác dừng mẫu. Xoay máy, mở và đóng bàn phím giữ nháp, không che nút gửi hay tin cuối. Hồi quy một lần gửi bằng 02. | 04 vòng đời run. 19 tiếp tục. 39 theo dõi cùng run trên kênh kia. |
| Đọc và tra cứu | Tái sử dụng toàn bộ tình huống trả lời của 52, kể cả nhiều vế, phần thiếu, xung đột, hướng dẫn liên hệ, quy trình và Form. Chạm thẻ, đọc nguyên văn, đổi ngày độc lập, quay lại đúng vị trí đọc và đủ bộ lọc. Kiểm cả thiếu nguồn và lỗi. | 11, 16–21, 26, 27 cung cấp kết quả. 32 nối tra cứu và nguồn. |
| Lịch sử, hồ sơ, memory và Feedback | Thử thao tác cá nhân trong [§6.5](../reviews/ticket-ownership-audit.md#ui-52) bằng cảm ứng. Hộp thoại dài vẫn đọc được nội dung chia sẻ, mở bàn phím vẫn thấy cách hủy, không giữ ghi chú của lượt khác. Không lập kho đồng bộ riêng. | 22, 24, 25, 28, 29 nối chức năng. 39 kiểm trên APK và Web. |
| Địa chỉ Backend nếu dùng biểu mẫu | Chỉ đề xuất vị trí và trạng thái nhập thử, địa chỉ không hợp lệ hoặc không kết nối được. FR-US-07 yêu cầu cấu hình được, chưa chốt có màn hình riêng. Không đổi đích thật hay xử lý token native trong 55. | 30 chọn cách cấu hình, quản lý phiên native và kiểm đổi đích. |

### Hai mức nghiệm thu

**UI Acceptance.** Kiểm từng nhóm trên trình duyệt với fixture cô lập có nhãn, tách hồi quy 01–02. Ghi vai trò, kênh, kích thước, responsive, trạng thái, tương tác, điều hướng, bàn phím, focus và nhãn hỗ trợ. Kiểm mạng và bản build mặc định. Không ghi thật từ mẫu, không báo thành công giả, không xây Backend, API, DB, Builder hoặc chạy model thật cho fixture.

**Functional Acceptance.** Ticket chức năng nối API và cơ sở dữ liệu thật, kiểm quyền, nghiệp vụ, AI/KG khi áp dụng, lỗi, đọc lại và liên thông qua các seam gốc. Ghi bằng chứng riêng theo [quy ước](../README.md#acceptance). UI đạt không đóng phần chức năng.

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
