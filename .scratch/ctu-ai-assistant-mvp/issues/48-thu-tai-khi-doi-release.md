# 48: Kiểm tải khi vừa hỏi, vừa dựng và đổi release

Status: ready-for-agent

Blocked by: 03, 42

Giai đoạn: P6

User story: 3, 4, 14, 32, 33, 91, 92, 97, 98, 99, 110, 113, 117

**Mục tiêu.** Tác giả biết người dùng nhìn thấy gì khi hệ thống bận, Builder đang chạy hoặc ADMIN chuyển đích giữa lượt hỏi.

**Phạm vi.** NFR-PF-01/02, PERFORMANCE §5. Ca kỹ thuật dùng câu tự soạn và 1–5 người đồng thời cho demo. Công cụ k6 hoặc Locust TBD. Chỉ tiêu H-03 DEFERRED, không lấy 5 hay 30 giây làm điều kiện đạt.

**Chủ trì và giao diện.** Client gọi REST + SSE qua proxy. `runtime` quản lý đồng thời và hàng đợi, `registry` ghim đích, `operations` cung cấp số đo để đối chiếu.

**Seam kiểm thử.** Seam 1 và 2. Hai đích Neo4j, Builder thật và release fixture cô lập. Adapter giả kiểm soát thời điểm chờ, hủy, lỗi. Đo riêng đường local với cấu hình được phép, tách số đo mô phỏng khỏi số đo thực.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | — |
| Backend/Domain Owner | 04 hàng đợi, 10 giữ đích, 42 số đo |
| Integration Owner | 48 nối tải qua proxy với dựng, đổi đích và đo |
| Acceptance Owner | 48 · S1+S2, hủy, quá tải, giữ nguồn và tách số đo |
| Dữ liệu và điều kiện kiểm | **Thử** · Builder thật, hai Neo4j. Đo riêng model local với cấu hình được phép. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [03](03-mo-hinh-local.md), [42](42-giam-sat-tu-vet-run.md).
- Không có ticket phụ thuộc trực tiếp.

## Tiêu chí nghiệm thu

- [ ] Thử một người theo từng đường lookup, direct, planner, tăng dần đồng thời rồi tạo đợt yêu cầu đột biến. Ghi môi trường, profile, thời gian chờ, tiến trình đầu, TTFT, tổng thời gian, p50/p95, số lệnh gọi và tài nguyên quan sát được.
- [ ] Hàng đợi đầy hoặc quá hạn trả `UNAVAILABLE` với thông báo bận, không tự chuyển cloud. Hủy giải phóng suất, kết nối lại không chạy trùng. Sau đợt tải, câu mới tiếp tục xử lý được.
- [ ] Hỏi khi đang build, kích hoạt lúc run đang chạy và rollback khi đích trước còn nguyên. Ghi thời gian build, chuyển đích, rollback. Run cũ giữ đúng phiên bản, trích dẫn, embedding và nguồn tới cuối. Run mới dùng đích mới, không ghi đè đích đang đọc.
- [ ] Báo cáo rõ trường hợp đã chạy và lỗi cần khắc phục. Không suy ra chất lượng pháp lý, SLA hay kết quả benchmark từ thử tải.

## Comments
