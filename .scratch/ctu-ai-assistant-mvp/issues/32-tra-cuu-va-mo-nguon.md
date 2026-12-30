# 32: Tìm văn bản theo ngày và mở đúng nguồn trích dẫn

Status: ready-for-agent

Blocked by: 17

Giai đoạn: P5

User story: 5, 38, 39, 41, 42, 43, 44, 45, 51, 70

**Mục tiêu.** Người dùng đi từ thẻ trích dẫn hoặc màn hình tra cứu tới đúng phiên bản điều khoản và kiểm tra tệp gốc (J3).

**Phạm vi.** FR-US-03, FR-US-04, ADR-0002. Màn hình chung Web và Android. Khung bên Web (story 43) là PROPOSED. Đường dẫn cấu trúc `unit_path` thật còn TBD.

**Chủ trì và giao diện.** `documents` phục vụ REST qua `ai.public` (đề xuất `lookup`) và đọc `files` bằng tham chiếu đã kiểm quyền, không nhận đường dẫn từ client. AI chỉ đọc đích được giữ. `chat` và `documents` dùng chung chi tiết căn cứ.

**Seam kiểm thử.** Seam 1. Ba vai trò, release fixture có hai phiên bản, nguồn tạm và bản chưa phát hành. Đổi release trong lúc đọc và thử tệp hỏng.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 52 tra cứu và chi tiết, 55 chạm |
| Backend/Domain Owner | 32 documents và tệp, 17 chọn phiên bản |
| Integration Owner | 32 nối tra cứu và thẻ đến cùng chi tiết nguồn |
| Acceptance Owner | 32 · S1, ba vai, đổi đích khi đọc, sai hash |
| Dữ liệu và điều kiện kiểm | **Thử** · hai phiên bản, tệp tạm và bản chưa phát hành. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [17](17-hieu-luc-va-chuyen-tiep.md).
- Ticket phụ thuộc trực tiếp gồm [39](39-dong-bo-web-android.md), [41](41-phat-hanh-sua-doi-that.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [52](52-ui-user.md), [55](55-ui-mobile.md).

Dùng cùng chi tiết 52 với hai ngữ cảnh. Kiểm mọi vai, năm bộ lọc, nguồn sai hash và ngày đã ghim.

## Tiêu chí nghiệm thu

- [ ] Người đã đăng nhập tìm bằng từ khóa, số hiệu, lĩnh vực, lọc theo hiệu lực, chuyển trang và tra theo `as_of`. Không sinh lượt chat. Mọi vai trò thấy cùng văn bản đã phát hành, không lộ khai báo nháp, staging hay tài liệu bị loại. Đổi active giữa lần đọc vẫn giữ cùng release tới khi đọc xong rồi nhả đích.
- [ ] Thẻ mở đúng nguyên văn, tên, số hiệu, cơ quan, ngày ban hành, điều khoản, phiên bản, hiệu lực tại mốc đã xét và sửa đổi liên quan. Đổi ngày độc lập trả đúng phiên bản khác, không thay nội dung đã trích.
- [ ] Khi đổi release, chi tiết của câu trả lời cũ vẫn giữ nguồn và nguyên văn đã lưu. Nếu không thể lấy thêm chi tiết cũ, thông báo giới hạn, không ghép phiên bản mới vào trích dẫn cũ.
- [ ] Mở đúng tệp gốc khi được phép hiển thị và SHA-256 khớp. Từ chối đường dẫn tùy ý hoặc tệp chưa được phép. Phân biệt không tìm thấy, thiếu tệp, sai hash và lỗi nguồn.

## Comments
