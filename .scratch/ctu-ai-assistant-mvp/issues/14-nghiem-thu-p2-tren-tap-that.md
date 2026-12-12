# 14: Nghiệm thu hỏi đáp trực tiếp trên tập văn bản thật

Status: needs-info

Blocked by: 03, 11, 13

Giai đoạn: P2

User story: 2, 3, 4, 5, 30, 31, 36, 41, 81, 82, 83, 91, 106, 108, 109, 112, 117

**Mục tiêu.** Tác giả kiểm được một câu hỏi tiếng Việt từ client tới model local và Graph Release thật, nhận đúng trích dẫn và biết schema đã đủ điều kiện mở rộng hay chưa.

**Phạm vi.** Chờ tập thử thật được tác giả cho phép và đủ đa dạng theo B-12, K-18, KNOWLEDGE_GRAPH §1.1. Gồm nghỉ phép, thai sản, định mức giờ giảng, công tác phí, quy trình có biểu mẫu, cơ cấu, chức năng nhiệm vụ, sửa đổi và thay thế. Chọn theo cấu trúc và quan hệ. Không tự thu thập nguồn, chốt schema hoặc mở rộng toàn dataset.

**Chủ trì và giao diện.** Builder và `releases` dựng, xác minh, phê duyệt, kích hoạt trên môi trường nghiệm thu tách biệt. Client dùng Public API của `conversations`, AI đọc đích đã phát hành. Dùng model local và embedding CPU thật, không dùng Cloud API.

**Seam kiểm thử.** Seam 2 đối chiếu staging, truy vấn đăng ký, báo cáo và descriptor. Seam 1 kiểm vai trò, REST, SSE và kết quả lưu. Giữ riêng bằng chứng tích hợp thật và kết quả CI dùng fixture.

## Tiêu chí nghiệm thu

- [ ] Từ bản bàn giao được phép, dựng lại được release có nguồn và index ONLINE. Đối chiếu schema thử, ràng buộc, cấu hình vector và full-text F-06, mẫu traversal được phép và khả năng truy nguyên. Bản ghi bị loại không xuất hiện trong index hay kết quả.
- [ ] Dùng các mẫu đọc của 08 để báo cáo đủ 8 câu hỏi năng lực theo KNOWLEDGE_GRAPH §9, ghi từng đáp án đối chiếu, nguồn và phần sai hoặc chưa kiểm. Chỉ mở rộng toàn dataset sau khi cả 8 đạt trên tập thật. Thiếu mẫu không được tính đạt. Không cần triển khai toàn bộ P3–P4 để chạy các truy vấn này.
- [ ] Sau xác nhận đúng vai trò và ADMIN kích hoạt, tra số hiệu, điều khoản và hỏi tự nhiên đều đi qua luồng trực tiếp thích hợp. Kiểm tiến trình, H1, trích dẫn, phiên bản tại ngày xét, nguyên văn và vị trí trên nguồn thật. Không phát kết luận thiếu căn cứ hoặc khi nguồn lỗi.
- [ ] Ghi riêng kết quả luồng đầu-cuối P1–P2 và tình trạng đủ điều kiện mở rộng schema trong Comments, kèm release, cấu hình, phiên bản model và giới hạn. Không thay bằng fixture, điểm benchmark hoặc ngưỡng hiệu năng.
- [ ] Báo tình trạng luồng thật để đối chiếu mốc C-08 khoảng 15/01/2027. Không hạ phạm vi trước mốc và không chờ tới mốc nếu đã đủ bằng chứng nghiệm thu.

## Comments
