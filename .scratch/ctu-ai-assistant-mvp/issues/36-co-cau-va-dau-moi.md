# 36: Tra cây đơn vị và đổi đầu mối gợi ý cho câu hỏi

Status: ready-for-agent

Blocked by: 20

Giai đoạn: P5

User story: 15, 16, 17, 26, 94, 95

**Mục tiêu.** ADMIN chọn đầu mối liên hệ theo chủ đề trên Web rồi kiểm tra cách Trợ lý giới thiệu đơn vị đó khi căn cứ thiếu thông tin.

**Phạm vi.** FR-AD-03, B-08, C-11. Bản chiếu tổ chức theo release chỉ đọc. Cho sửa thông tin vận hành và đề xuất thay đổi cơ cấu kèm nguồn. Dùng danh sách đơn vị và chủ đề sẵn có, không thêm module.

**Chủ trì và giao diện.** `admin` gọi `operations` đọc cây theo ngày, lưu thông tin vận hành theo `org_id` và ghi đề xuất. Backend cấp liên hệ cho luồng 20. `registry` đổi bản chiếu cùng release.

**Seam kiểm thử.** Seam 1 và 2. Hai release fixture có đổi tên hoặc sáp nhập. Sửa thông tin bằng REST, hỏi qua SSE, chạy job và kích hoạt bản thử đã xác minh, thử cả rollback.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 54 tạo và theo dõi, 53 xác minh, 52 liên hệ |
| Backend/Domain Owner | 36 vòng đời đề xuất, trạng thái, dữ liệu vận hành. 34 xác minh |
| Integration Owner | 36 [điều phối đề xuất](../reviews/ticket-ownership-audit.md#co-cau-36), kiểm cây sau kích hoạt và rollback |
| Acceptance Owner | 36 · S1+S2, một đề xuất, hai mốc, kiểm gợi ý qua 20 |
| Dữ liệu và điều kiện kiểm | **Thử** · hai release đổi tên hoặc sáp nhập. 13 và 41 kiểm nguồn thật. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [20](20-don-vi-phu-trach-va-lien-he.md).
- Ticket phụ thuộc trực tiếp gồm [47](47-kiem-tra-quyen-va-an-toan.md), [50](50-doi-chieu-nghiep-vu-tren-tap-that.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [52](52-ui-user.md), [53](53-ui-legal-officer.md), [54](54-ui-admin.md).
- Phối hợp ngoài DAG với [13](13-anh-xa-van-ban-that.md), [34](34-doi-chieu-va-xac-minh.md), [35](35-dieu-hanh-release-tren-web.md), [41](41-phat-hanh-sua-doi-that.md).

36 điều phối một đề xuất có nguồn từ lúc ADMIN tạo và theo dõi ở 54 đến khi 53 xem xét, 34 xác minh từng mục và 35 tích hợp J6. Dùng hai release thử, kiểm cây trước và sau kích hoạt, khi rollback và gợi ý qua 20. Không sửa trực tiếp Neo4j hay cây pháp lý. B-08 CONFIRMED theo dataset và văn bản đã xác minh. 13 đối chiếu org_id và lịch sử thật, 41 kiểm liên thông khi đủ mẫu. Đường vào snapshot thật và B-06 còn TBD.

## Tiêu chí nghiệm thu

- [ ] Chỉ ADMIN thao tác quản trị. Xem đúng cây tại hai mốc. Sửa tên hiển thị, thông tin liên hệ có nguồn và đầu mối theo chủ đề có audit, không đổi tên pháp lý hay ghi thẳng đồ thị.
- [ ] Khi căn cứ không chỉ định đơn vị, câu trả lời nêu đầu mối đã chọn là gợi ý. Khi có đơn vị được giao, căn cứ đó ưu tiên. Thiếu liên hệ chỉ nêu tên. Không dùng đơn vị dành riêng cho tài khoản làm căn cứ.
- [ ] Đề xuất không có căn cứ không được đưa vào cơ cấu pháp lý. Đề xuất có nguồn vẫn chờ xác minh. Dùng snapshot thử tiếp theo để chứng minh chỉ sau xác minh, phê duyệt và kích hoạt mới đổi cây. Rollback trả đúng bản chiếu cũ. Tích hợp đầu vào thật thuộc nhóm B.

## Comments
