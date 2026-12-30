# 08: Lần theo tác động và phát hiện quan hệ chưa xác minh

Status: ready-for-agent

Blocked by: 07

Giai đoạn: P2

User story: 8, 24, 26, 37, 38, 73, 74, 75, 76, 78, 107, 108, 112

**Mục tiêu.** Người rà soát theo dõi được nguồn và đích của một thay đổi, quy định nào bị tác động và liên kết nào cần xác minh trước khi dùng.

**Phạm vi.** Mở rộng job trên fixture từ điều khoản tới quan hệ và báo cáo đối chiếu. Áp dụng toàn bộ ánh xạ E-04 theo KG_BUILDER §3.2, các khái niệm E-05, E-06, E-08, B-08 và B-10. Cách biểu diễn vật lý là PROPOSED. Không bắt buộc mã hóa điều kiện, gợi ý phân giải thực thể bằng LLM hay dựng quy trình nâng cao (EXPERIMENTAL hoặc P7).

**Chủ trì và giao diện.** Builder `plan` ánh xạ, `writer` ghi staging, `verify` xuất đối chiếu qua registry. Mẫu đọc đã đăng ký trong `graph` dùng chung cho xác minh và tra cứu sau phát hành. API không đọc staging trực tiếp.

**Seam kiểm thử.** Seam 2 với job, fixture có thay đổi và thiếu nguồn, PostgreSQL và Neo4j thật, tệp tạm, adapter embedding giả. Đối chiếu riêng dữ liệu có nguồn, dữ liệu dẫn xuất và danh sách chờ xác minh.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 53 quan hệ qua 34 |
| Backend/Domain Owner | 08 ánh xạ quan hệ, mẫu đọc đăng ký |
| Integration Owner | 08 nối quan hệ, truy vấn và báo cáo staging |
| Acceptance Owner | 08 · S2, tám tác động, tám truy vấn, nguồn |
| Dữ liệu và điều kiện kiểm | **Thử** · thay đổi có nguồn, thiếu nguồn và nhãn gốc. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [07](07-dung-dieu-khoan-tren-staging.md).
- Ticket phụ thuộc trực tiếp gồm [13](13-anh-xa-van-ban-that.md), [16](16-tim-bo-sung-bon-kenh.md), [17](17-hieu-luc-va-chuyen-tiep.md), [34](34-doi-chieu-va-xac-minh.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [53](53-ui-legal-officer.md).

## Tiêu chí nghiệm thu

- [ ] Phân biệt `BASED_ON`, `CITES`, `GUIDES`, `CONSOLIDATES` và `TransitionRule`. Hợp nhất không tự đổi hiệu lực. Nhãn chưa phân loại giữ `source_label`, vị trí không khớp để `UNDETERMINED`, cảnh báo và không suy luận hiệu lực.
- [ ] Kiểm đủ `AMEND`, `SUPPLEMENT`, `REPLACE`, `REPEAL`, `EXPIRE`, `SUSPEND`, `RESUME`, `CORRECT` trên phạm vi `DOCUMENT` hoặc `UNIT` thích hợp. Có ca hết hạn không có văn bản khác, nhiều lần tạm ngưng và đính chính chưa đủ căn cứ thay đổi nội dung.
- [ ] Thay đổi nội dung chỉ gắn `TERMINATES` hoặc `PRODUCES` khi đã xác minh. Bãi bỏ không tự tạo phiên bản mới. Giữ nguyên văn gốc và sửa đổi khi bản ghép chưa xác minh. Cạnh dẫn xuất truy được quy tắc sinh và không làm căn cứ trực tiếp.
- [ ] Truy được đối tượng nhiều chiều và điều kiện nguyên văn có nguồn theo phiên bản, lịch sử đổi tên, tách, nhập đơn vị và chức năng tại ngày xét. Nhãn đối tượng cấp văn bản chỉ để ưu tiên. Đề xuất của Local LLM chưa xác minh không dùng để kết luận.
- [ ] Quy trình có phiên bản và nguồn, chỉ tách bước khi có căn cứ rõ. Phân biệt phụ lục quy định với `Form` có tệp, hiệu lực, phiên bản và thay thế riêng. Kiểm `APPEARS_IN`, `ATTACHED_TO`, `ISSUES_FORM`, `USES_FORM` và chỉ dùng `REQUIRES_FORM` khi có căn cứ bắt buộc. Cảnh báo biểu mẫu chưa rõ nguồn hoặc hiệu lực.
- [ ] Chạy đủ 8 câu hỏi năng lực của KNOWLEDGE_GRAPH §9 trên staging có đủ quan hệ bằng mẫu đọc đăng ký, không cần LLM. Đối chiếu phiên bản và nguồn tạo, tác động, căn cứ, đối tượng và đơn vị, trách nhiệm từng bước, quy định chung và riêng, chuyển tiếp, chức năng theo ngày. Các mẫu này dùng lại được cho báo cáo 09 và tập thật 14.

## Comments
