# 42: Phát hiện lượt chậm hoặc lỗi trên trang giám sát

Status: ready-for-agent

Blocked by: 26

Giai đoạn: P6

User story: 3, 14, 97, 98, 99, 103, 113, 115

**Mục tiêu.** ADMIN nhận ra thành phần nào không khả dụng và thời gian chờ nằm ở đâu, từ số liệu của các lượt hỏi đã chạy.

**Phạm vi.** FR-AD-07, NFR-PF-01, NFR-OP-01. Hoàn thiện vết bắt đầu ở 02 cho lookup, direct và planner. Dùng PostgreSQL và trang quản trị cơ bản, không thêm container quan sát. Ngưỡng hiệu năng H-03 DEFERRED. Nếu C-08 được áp dụng và FR-QA-12 đã hạ mức, thay phụ thuộc 26 bằng 04 và 21, chỉ đo đường có thật. Hiện giữ nguyên 26.

**Chủ trì và giao diện.** `runtime` trả thống kê kỹ thuật cho `conversations`. `operations` tổng hợp vết, `health` và `/metrics` của vLLM khi có. `admin` chỉ hiển thị số liệu vận hành đã lọc.

**Seam kiểm thử.** Seam 1. Tạo bộ lượt tự soạn trên fixture, adapter giả điều khiển chờ/lỗi, các đường xử lý và cờ khác nhau. Đối chiếu số liệu API với SSE, kiểm bổ trợ kết nối metrics khi demo local.

## Tiêu chí nghiệm thu

- [ ] Ghi cho mỗi run cả thành công và lỗi, gồm độ trễ từng bước và kênh, hàng đợi, tiến trình đầu, TTFT tới nội dung đã kiểm đầu tiên nếu có, tổng thời gian, token, số lần gọi, provider, profile, model id/phiên bản, release và đường xử lý.
- [ ] Vết có cấu hình và chỉ số truy xuất, cờ thực dùng, phiên bản và kết quả Decision Policy khi có, trạng thái, lỗi và mã lý do. Không bịa giá trị cho bước không chạy. Log JSON có `request_id`, che dữ liệu nhạy cảm. Không có câu hỏi, câu trả lời, memory, prompt hoặc khóa.
- [ ] Chỉ ADMIN xem sức khỏe từng dịch vụ, Neo4j active, embedding, model server, p50/p95 từ vết run, tải hàng đợi, GPU và KV cache khi vLLM bật. Khi Colab tắt, phân biệt không có số liệu với giá trị 0.
- [ ] Thử lỗi model, đầy hàng đợi, tăng `UNAVAILABLE`, đĩa gần đầy và build lỗi theo phương án cảnh báo PROPOSED. Thiếu metrics không làm mất trạng thái còn lại.
- [ ] Với thành phần EXPERIMENTAL đã có, thử tắt qua cấu hình và kiểm vết thực dùng. Giữ RRF, quy tắc, Template Planner, H1 và full-text F-06 tương ứng. Không tắt Answer Verifier, không yêu cầu viết biến thể để thử cờ.

## Comments
