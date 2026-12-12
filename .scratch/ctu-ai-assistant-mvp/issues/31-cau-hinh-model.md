# 31: Đổi model theo nhiệm vụ và thử kết nối trong đúng môi trường

Status: ready-for-agent

Blocked by: 03

Giai đoạn: P5

User story: 96, 97, 113, 115, 116

**Mục tiêu.** ADMIN thay endpoint hoặc profile trên Web, kiểm tra kết nối trước khi chọn, rồi quan sát lượt mới dùng đúng cấu hình. Tác giả thử riêng chế độ API model.

**Phạm vi.** FR-AD-05, ADR-0001, A-06/K-17. Local chạy chính. Chỉ mở API model trong cấu hình thử có kho riêng và bộ thử được phép gửi ra ngoài. Cả yêu cầu kiểm tra kết nối cũng chịu giới hạn này. Không thêm cơ chế phân quyền văn bản.

**Chủ trì và giao diện.** `operations` lưu profile và gán vai trò trong PostgreSQL, `admin` thao tác qua REST, `health` kiểm qua AI. `models` chọn adapter tại điểm ghép ứng dụng. Dùng cùng port cho local và API model.

**Seam kiểm thử.** Seam 1. Thay adapter tại port để ghi nhận đích, số lần gọi, timeout và lỗi. Mô phỏng hai cấu hình tách biệt, không gọi Cloud API trong CI. Nếu thiếu bộ thử được phép thì chỉ thử local hoặc adapter giả. Dùng descriptor thử cho ràng buộc embedding trước khi có release. Kiểm tích hợp đổi release ở 47.

## Tiêu chí nghiệm thu

- [ ] Chỉ ADMIN lưu hoặc đổi engine, endpoint, model id, cửa sổ ngữ cảnh, khả năng, tham số sinh và thông tin phiên bản. Ghi thông tin quantization nếu có, không bắt buộc thử lượng tử hóa. Có assignment theo router, planner, generator, judge, embedding, reranker cho thành phần đã có. Không yêu cầu chạy thành phần EXPERIMENTAL.
- [ ] Kiểm tra kết nối thành công hoặc thất bại đều không đổi assignment. Đổi cấu hình có audit, giữ bí mật ngoài log, state và phản hồi. Run mới ghi profile thực dùng, run cũ giữ cấu hình trước đó.
- [ ] Trong cấu hình thử riêng, đổi sang adapter API model bằng cấu hình, dùng cùng luồng và kiểm đúng provider qua port giả. Từ chối cấu hình trộn nguồn, kết nối, Graph Release phục vụ, tài khoản, hội thoại hay memory thật. Kiểm cả ngữ cảnh và căn cứ. Không mặc định fixture hoặc quyền phổ biến nội bộ cho phép gửi ra ngoài.
- [ ] Local lỗi không có lệnh gọi cloud. Thay profile embedding không thay cấu hình truy xuất của release hiện hành. Yêu cầu dựng release mới khi đổi model embedding.

## Comments
