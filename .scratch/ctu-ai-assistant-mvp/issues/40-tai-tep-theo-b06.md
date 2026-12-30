# 40: Tải tệp nguồn và nhận kết quả bàn giao theo B-06

Status: needs-info

Blocked by: 33

Giai đoạn: P5

User story: 72, 76, 77, 87, 105, 106

**Mục tiêu.** Người phụ trách tải một văn bản được phép lên Web, kiểm tra đúng tệp và thấy trạng thái bàn giao hoặc lỗi cần sửa.

**Phạm vi.** FR-LO-02, NFR-SC-03. Chờ tác giả xác định đường từ upload và hiệu chỉnh sang dữ liệu có cấu trúc (B-06 TBD), quy ước tệp và khai báo quyền. Chưa chốt endpoint, không thiết kế pipeline dataset, OCR, parse hoặc chuẩn hóa văn bản.

**Chủ trì và giao diện.** `legal` gọi API tiếp nhận của `documents` sau khi có cách bàn giao. Lưu tệp hợp lệ qua `files` và nối khai báo, thông tin quyền cùng lịch sử và audit của 33.

**Seam kiểm thử.** Seam 1. Dùng tệp thật đã được phép trong môi trường nghiệm thu cô lập, tài khoản ba vai trò, ca sai loại, sai tên và quá kích thước theo quy định được cung cấp.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 53 chọn tệp và theo dõi bàn giao |
| Backend/Domain Owner | 40 tiếp nhận, kiểm tệp và quyền. 33 khai báo |
| Integration Owner | 40 nối upload với files, khai báo và kết quả bàn giao |
| Acceptance Owner | 40 · S1 + Web, tệp sai, quyền, hash và lỗi |
| Dữ liệu và điều kiện kiểm | **Thật** · B-06, tệp được phép và quy ước nhận tệp. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [33](33-khai-bao-van-ban.md).
- Ticket phụ thuộc trực tiếp gồm [41](41-phat-hanh-sua-doi-that.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [53](53-ui-legal-officer.md).

Chờ xác nhận. Nối biểu mẫu 53 vào files và khai báo 33. Kiểm loại, tên, kích thước, đường dẫn, quyền và hash, không tự OCR.

## Tiêu chí nghiệm thu

- [ ] Chỉ LEGAL_OFFICER hoặc ADMIN tải được. Kiểm quyền, loại, kích thước, tên và đường dẫn trước lưu. Từ chối tệp không hợp lệ, không ghi đè hay để xuất hiện bản ghi thành công giả.
- [ ] Tệp hợp lệ mở lại đúng hash và bản khai, giữ lịch sử thay đổi, trạng thái bàn giao và lý do lỗi. Tệp chưa rõ quyền không được xuất bản, lập chỉ mục hay đưa vào hỏi đáp.
- [ ] Đối chiếu đầu ra bàn giao theo phương án B-06 đã được tác giả xác nhận. Upload hoặc sửa metadata chưa tự đổi active. Ghi bằng chứng thật đã che trong Comments. Không đóng bằng fixture.

## Comments
