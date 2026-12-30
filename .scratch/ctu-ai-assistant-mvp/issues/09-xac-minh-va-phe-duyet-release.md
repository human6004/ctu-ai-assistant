# 09: Xem chênh lệch và xác nhận Graph Release đã kiểm tra

Status: ready-for-agent

Blocked by: 07

Giai đoạn: P2

User story: 76, 81, 82, 83, 87, 93, 99, 109, 110, 112

**Mục tiêu.** LEGAL_OFFICER hoặc ADMIN biết bản dựng thay đổi gì, vì sao bị từ chối và chỉ xác nhận được nội dung đã qua kiểm tra bắt buộc.

**Phạm vi.** Từ `Readback` tới `Verified` hoặc `Failed`, rồi `Verified → Approved` theo C-01, FR-LO-07 và FR-LO-09. Fixture cô lập chỉ kiểm hành vi. Nghiệm thu schema trên văn bản thật thuộc 14.

**Chủ trì và giao diện.** Builder `verify` xuất báo cáo, diff, bản chiếu tổ chức và descriptor qua registry. Backend `releases` phục vụ REST xem kết quả và xác nhận. Đề xuất dùng danh sách ID và hash đã lưu theo release để so sánh, Builder không kết nối Neo4j active.

**Seam kiểm thử.** Seam 2 dùng hai snapshot thử, PostgreSQL và Neo4j thật, tệp tạm, adapter embedding giả. Seam 1 kiểm báo cáo, quyền và chuyển trạng thái qua REST.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 53 báo cáo và duyệt, 54 xem dấu duyệt |
| Backend/Domain Owner | 09 kiểm toàn vẹn, diff, duyệt nội dung |
| Integration Owner | 09 nối báo cáo Builder với REST duyệt |
| Acceptance Owner | 09 · S2+S1, quyền, lỗi, ghi rõ truy vấn chưa kiểm |
| Dữ liệu và điều kiện kiểm | **Thử** · hai snapshot. 34 kiểm đủ tám ca khi có 08. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [07](07-dung-dieu-khoan-tren-staging.md).
- Ticket phụ thuộc trực tiếp gồm [10](10-kich-hoat-va-rollback-release.md), [34](34-doi-chieu-va-xac-minh.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [53](53-ui-legal-officer.md), [54](54-ui-admin.md).

09 giữ Verified → Approved. Ghi riêng ca chưa kiểm, chạy đủ truy vấn khi có 08, 34 đối chiếu lại.

## Tiêu chí nghiệm thu

- [ ] Đối chiếu số node, quan hệ và mẫu với GraphPlan. Thiếu nguồn, chồng lấn phiên bản không giải thích được, vector sai, index chưa ONLINE hoặc cấu hình analyzer sai khiến release `Failed`. Active cũ giữ nguyên. Kiểm full-text F-06 với analyzer khai báo rõ, tách âm tiết, giữ dấu, không lọc từ dừng.
- [ ] Báo cáo đủ 8 câu hỏi năng lực KNOWLEDGE_GRAPH §9. Chạy các truy vấn đã đăng ký, không dùng LLM. Kiểm ngay phiên bản và nguồn tạo trên fixture tối thiểu của 07. Phân biệt đạt, sai, chưa kiểm được vì thiếu dữ liệu hoặc truy vấn. Chưa kiểm không tính đạt. Khi có 08, báo cáo phải chạy đủ tám truy vấn đã đăng ký. Lát 34 đối chiếu báo cáo trên Web.
- [ ] `Verified` chỉ khi kiểm hợp lệ, toàn vẹn và nhất quán đạt trong phạm vi release. Không đòi đủ runtime P3–P4 để thử P2. Benchmark và ngưỡng điểm vẫn DEFERRED (I-04).
- [ ] Báo cáo nêu mốc so sánh hoặc lần dựng đầu, văn bản mới, phiên bản mới, tác động mới và quan hệ bị mất. Kiểm lần đầu và hai bản tối thiểu có thay đổi phiên bản. Descriptor giữ ID release, hash snapshot và plan, fingerprint schema, phiên bản Builder, profile embedding, số chiều, cấu hình full-text, trạng thái index, số node và cạnh, báo cáo và diff. Nội dung bản dựng bất biến.
- [ ] Chỉ LEGAL_OFFICER hoặc ADMIN xác nhận được `Verified`. Từ chối USER, trạng thái sai và xác nhận trùng. Ghi người, thời điểm vào descriptor và audit. Worker không tự phê duyệt hay kích hoạt.

## Comments
