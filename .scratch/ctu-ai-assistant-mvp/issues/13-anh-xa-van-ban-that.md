# 13: Đối chiếu phiên bản, định danh và quan hệ trên văn bản thật

Status: needs-info

Blocked by: 08, 12

Giai đoạn: P2

User story: 37, 38, 41, 45, 73, 74, 75, 76, 94, 105, 107, 108, 109, 111

**Mục tiêu.** Người kiểm tra theo được một điều khoản trong bản bàn giao thật qua các lần thay đổi và lần về đúng đoạn nguồn, kể cả sau đánh số lại.

**Phạm vi.** Chờ tác giả cung cấp mẫu và quy ước cấu trúc, văn bản không chia điều, phiên bản, tác động, metadata, định danh và đánh số lại (B-02–B-05, B-09). Chờ mức nhãn, cách biểu diễn bảng, thông tin tổ chức, liên hệ và phạm vi nguồn thực tế (B-07, B-08, B-10, B-11, C-07). Giữ phần CONFIRMED về xác minh, nguồn cơ cấu và biểu mẫu. Không chờ đường upload B-06.

**Chủ trì và giao diện.** Builder `intake` và `plan` đưa bản bàn giao vào luồng ghi staging và đối chiếu đã có. Tách ánh xạ định dạng ngoài khỏi khái niệm dùng chung. Schema vật lý và `unit_path` còn TBD tới khi kiểm chứng trên tập thử.

**Seam kiểm thử.** Seam 2 dùng các mẫu thật được phép, PostgreSQL và Neo4j thật, kho tệp cô lập. So báo cáo với tệp và đoạn nguồn tương ứng. Adapter embedding giả dùng để kiểm chạy lại, tích hợp local thật ở 14.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 53 đối chiếu qua 34 |
| Backend/Domain Owner | 13 ánh xạ, định danh và lịch sử đơn vị |
| Integration Owner | 13 nối adapter với kế hoạch dựng và nguồn |
| Acceptance Owner | 13 · S2, đánh số lại, nguyên văn, hash, `org_id` và lịch sử |
| Dữ liệu và điều kiện kiểm | **Thật** · mẫu và quy ước đã bàn giao. Có thể giả lập embedding. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [08](08-doi-chieu-quan-he-phap-ly.md), [12](12-tiep-nhan-snapshot-that.md).
- Ticket phụ thuộc trực tiếp gồm [14](14-nghiem-thu-p2-tren-tap-that.md), [41](41-phat-hanh-sua-doi-that.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [53](53-ui-legal-officer.md).
- Phối hợp ngoài DAG với [36](36-co-cau-va-dau-moi.md).

Đối chiếu định danh, đánh số lại, tác động, hash, `org_id` và lịch sử trên nguồn thật. Tách phần chưa có mẫu của luồng 36.

## Tiêu chí nghiệm thu

- [ ] Đối chiếu được văn bản có và không có điều khoản, quyết định ban hành kèm theo, phụ lục, bảng và biểu mẫu theo phạm vi bàn giao. Định vị trích dẫn khớp văn bản, phiên bản, nguyên văn và nguồn. Mẫu thiếu phải ghi rõ giới hạn.
- [ ] Cùng thực thể giữ định danh ổn định qua các snapshot theo quy ước được cung cấp. Thử sửa đổi và đánh số lại, kiểm được cả nhãn cũ và mới. Không gộp nhầm văn bản trùng số khác cơ quan. Không ghi đè lịch sử.
- [ ] Mức tác động và nguồn đã xác minh quyết định mức suy luận được phép. Dữ kiện thiếu, quan hệ mơ hồ hoặc phiên bản chưa rõ được báo lại. Không tự đặt quy ước biên `effective_to` hay suy diễn phạm vi ngoài nguồn.
- [ ] Đối chiếu đơn vị và lịch sử theo căn cứ, giữ cùng `org_id` cho bản chiếu, tách liên hệ vận hành khỏi tri thức pháp lý. Cảnh báo nhãn, điều kiện, bước hoặc biểu mẫu chưa xác minh.
- [ ] Chạy lại cùng đầu vào và cấu hình giữ plan hash, tái dùng đúng vector tương thích. Báo cáo ghi mẫu thật đã kiểm, sai lệch và phần chưa kiểm. Không dùng kết quả fixture để đóng ticket.

## Comments
