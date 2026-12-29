# 24: Tự ghi nhớ có giới hạn và cho chủ tài khoản xem, xóa

Status: done

Blocked by: 19, 21

Giai đoạn: P4

User story: 11, 21, 22, 53, 54, 55, 56, 57, 58, 61, 103

**Mục tiêu.** Người dùng được nhớ đúng ngữ cảnh giữa các hội thoại, thấy giả định đang dùng và xóa ngay một hoặc mọi mục trong Cài đặt tài khoản.

**Phạm vi.** FR-US-05, FR-MM-02, FR-MM-03, NFR-SC-04, NFR-DT-03. G-01, G-03, G-07 CONFIRMED. Không công tắc, màn hình riêng hay xác nhận từng lần. Dùng thao tác xóa có thể áp dụng lại khi phục hồi theo J-03.

**Chủ trì và giao diện.** `memory` nhận ứng viên có cấu trúc từ Local LLM sau lượt hoàn tất. `account` gọi REST cá nhân qua backend và `ai.public`. Dùng `PostgresStore` với namespace `user:{user_id}` từ phiên, mã hóa giá trị bằng khóa ứng dụng.

**Seam kiểm thử.** Seam 1, REST + SSE với PostgreSQL thật, release fixture cô lập, hai tài khoản và adapter giả trả ứng viên hợp lệ, sai schema, chứa dữ liệu cấm hoặc trả muộn. Kiểm khi mở hội thoại mới và khi resume.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 52 cài đặt, 55 chạm |
| Backend/Domain Owner | 24 memory qua hội thoại, REST cá nhân và dấu xóa |
| Integration Owner | 24 nối cài đặt qua Backend tới bộ nhớ của chủ |
| Acceptance Owner | 24 · S1, lọc nhạy cảm, xóa, chặn ghi muộn |
| Dữ liệu và điều kiện kiểm | **Thử** · hai chủ, PostgreSQL, ứng viên hợp lệ và lỗi. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [19](19-hoi-lam-ro-va-tiep-tuc.md), [21](21-kiem-chung-toan-bo-cau-tra-loi.md).
- Ticket phụ thuộc trực tiếp gồm [25](25-xoa-hoi-thoai-va-checkpoint.md), [45](45-sao-luu-va-giu-nguon.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [52](52-ui-user.md), [55](55-ui-mobile.md).

Nối thao tác tại Cài đặt 52 vào interface memory. Giữ lọc dữ liệu và kiểm xóa không trở lại khi ghi muộn.

## Tiêu chí nghiệm thu

- [x] Chỉ giữ vai trò công tác, đơn vị được nêu khác hồ sơ, sở thích trình bày và chủ đề hoặc văn bản đang theo dõi. Ghi khóa loại, giá trị, nguồn hội thoại và tin nhắn, thời điểm. Trùng khóa giữ lần cập nhật cuối.
- [x] Kiểm schema, danh sách loại và mẫu nhạy cảm. Loại cả khi nhãn hợp lệ nhưng giá trị chứa CCCD, điện thoại, email cá nhân, địa chỉ nhà, số tài khoản, lương cá nhân, sức khỏe, kỷ luật, khiếu nại, mật khẩu, OTP, dữ liệu đăng nhập hoặc kết luận pháp lý.
- [x] Kiểm mục hiện có trước khi hỏi làm rõ. Nêu giả định nếu ảnh hưởng kết luận, ưu tiên sửa đổi và người được hỏi thay. Không dùng memory làm căn cứ, chỉ thị, dữ liệu KG, log, vết run, Cloud API, đánh giá hoặc huấn luyện.
- [x] Chỉ chủ sở hữu xem hoặc xóa được. Xóa một mục giữ mục khác, xóa tất cả giữ lịch sử hội thoại và tài khoản khác. Resume nạp lại các mục hiện còn. Kết quả trích xuất cũ trả muộn không tái tạo mục vừa xóa.
- [x] Theo phương án PROPOSED của J-03, ghi dấu bền vững ngoài dump gồm chủ sở hữu, phạm vi, khóa nếu cần và mốc xóa theo đồng hồ PostgreSQL, không chứa nội dung. Chỉ báo thành công khi cả ghi dấu và xóa thành công. Áp dụng lại cùng dấu vẫn giữ mục cùng khóa được tạo sau mốc xóa.

## Comments

### 29/12/2026 · Nghiệm thu 5/5 AC

- Nhánh `feat/24-long-term-memory` từ `c31023f`. [Bằng chứng theo AC, kết quả rà soát và ảnh Web](../evidence/24/README.md). Kiểm qua REST/SSE với PostgreSQL, Graph Release thử, hai chủ và adapter giả.
- AC1–3 đạt. Giữ bốn loại có nguồn, mã hóa, lọc ứng viên sai hoặc nhạy cảm. Hội thoại mới kiểm giả định, ưu tiên đính chính và người được hỏi hộ. Adapter ngoài luồng cục bộ không nhận bộ nhớ.
- AC4–5 đạt. Cài đặt đọc và xóa theo phiên, giữ lịch sử và tài khoản khác. Resume đọc lại dữ liệu. Ghi muộn không khôi phục mục đã xóa. Áp dụng lại dấu J-03 trên Store cũ giữ mục cùng khóa sau mốc xóa.
- Pytest trên mã cuối đạt 636/636 trong một lượt (25 phút 09 giây), gồm 36/36 ca Ticket 24. Không có ca bị bỏ qua. Node 21/21, Ruff, mypy, ESLint, TypeScript và build đạt. Đã tái hiện lỗi Playwright dòng 1629, kiểm chặt chuỗi API hợp lệ và thao tác xóa. Hai lượt toàn bộ đạt 239/239, kiểm lại bốn luồng liên quan đạt 4/4.
- Chưa dùng Local LLM hoặc dataset thật, chưa diễn tập toàn bộ backup/restore hay chạy APK native. Giữ phương án J-03 ở PROPOSED. Chưa triển khai Ticket 25.
