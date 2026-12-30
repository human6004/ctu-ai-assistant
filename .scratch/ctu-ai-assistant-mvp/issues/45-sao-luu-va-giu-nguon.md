# 45: Sao lưu mã hóa và giữ nguồn của trích dẫn cũ

Status: ready-for-agent

Blocked by: 22, 24

Giai đoạn: P6

User story: 51, 101, 102, 108, 109

**Mục tiêu.** ADMIN tạo bản sao ngoài volume đang chạy. Câu trả lời cũ vẫn có nguồn để đối chiếu sau nhiều vòng sao lưu và thay release.

**Phạm vi.** J-03, E-07, FR-AD-08, NFR-OP-01. Script dùng công cụ sẵn có cho PostgreSQL và bản lưu snapshot cùng tệp nguồn. Không dump riêng Neo4j, không WAL, không màn hình sao lưu.

**Chủ trì và giao diện.** `backup` đọc registry, File Storage và kiểm dấu xóa độc lập theo phương án PROPOSED của J-03. Tác vụ dọn ở backend kiểm lại tham chiếu trước khi xóa bản lưu. Giữ descriptor mọi release.

**Seam kiểm thử.** Seam 1 và 2. Dùng hội thoại tham chiếu release cũ và ít nhất ba release fixture trên kho tạm. Bổ trợ bằng chạy script với khóa và thư mục thử riêng, giải mã, so hash, ép qua nhiều vòng giữ. Hủy toàn bộ sau kiểm thử.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | — |
| Backend/Domain Owner | 45 sao lưu, mã hóa và thu hồi bản lưu |
| Integration Owner | 45 nối registry, tệp nguồn, kho lưu và dấu xóa |
| Acceptance Owner | 45 · S1+S2, giải mã, so hash, giữ nguồn cũ qua nhiều vòng |
| Dữ liệu và điều kiện kiểm | **Thử** · ít nhất ba release, khóa riêng, chạy pg_dump và age. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [22](22-lich-su-va-xuat-hoi-thoai.md), [24](24-ghi-nho-va-xoa-giua-hoi-thoai.md).
- Ticket phụ thuộc trực tiếp gồm [46](46-khoi-phuc-sau-khi-xoa.md).

## Tiêu chí nghiệm thu

- [ ] Mặc định `pg_dump -Fc` hằng ngày, giữ 7 bản gần nhất, tần suất và số bản cấu hình được. `age` mã hóa ngoài volume chạy. Khóa riêng không nằm cùng bản sao, Git hay image, có bản sao khóa tách biệt dùng được.
- [ ] Giữ nóng snapshot hai release gần nhất theo mặc định. Nén và mã hóa riêng snapshot cũ cùng tệp nguồn ngoài vòng 7 bản, chỉ bỏ bản nóng sau khi kiểm mở được, khớp hash và descriptor. Khi lỗi giữ lại bản đọc được.
- [ ] Chạy tác vụ tự động với bản cũ còn hội thoại tham chiếu, kiểm vẫn đọc được nguồn. Khi không còn tham chiếu và đã ra khỏi nhóm giữ nóng, dọn được bản lưu cũ, không xóa tệp còn dùng ở release khác.
- [ ] Nhật ký xóa hiện hành độc lập với vòng dump, không chứa nội dung đã xóa. Không dọn dấu khi còn bản có thể khôi phục dữ liệu đó. Kiểm bản thử không xuất hiện trong kho sao lưu vận hành.

## Comments
