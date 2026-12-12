# 49: Mở và đóng đường dùng thử HTTPS qua reverse proxy

Status: ready-for-agent

Blocked by: 04

Giai đoạn: P6

User story: 1, 3, 33, 64, 117, 118

**Mục tiêu.** Tác giả có thể phục vụ một phiên dùng thử từ xa có đăng nhập rồi đóng đường truy cập mà hệ thống vẫn hoạt động trong LAN.

**Phạm vi.** H-04/H-05. Mặc định laptop hoặc LAN. Địa chỉ tunnel người dùng chỉ trỏ tới proxy, tách khỏi endpoint LLM trên Colab. Không triển khai production tại trường. Chỉ mở phiên thử từ xa khi được phép cho phiên đó.

**Chủ trì và giao diện.** Cấu hình vận hành Compose và reverse proxy dùng TLS, giới hạn theo IP và tài khoản, chuyển tiếp stream xác thực đến FastAPI. Không cung cấp thông tin kết nối dịch vụ nội bộ cho client.

**Seam kiểm thử.** Seam 1. Kiểm đăng nhập, yêu cầu bị từ chối và đọc SSE qua proxy. Bổ trợ bằng cấu hình cổng và phiên tunnel thử được phép, tách khỏi dữ liệu phục vụ. Không đưa fixture nội bộ ra Internet.

## Tiêu chí nghiệm thu

- [ ] Từ địa chỉ HTTPS tạm chỉ truy cập được Web và Public API qua proxy. Yêu cầu nghiệp vụ chưa đăng nhập bị chặn. Không công bố cổng API trực tiếp, worker, PostgreSQL, Neo4j, embedding hoặc model server qua tunnel này.
- [ ] Với tài khoản thử và câu phi pháp lý, nhận tiến trình theo thời gian thực, không đợi proxy gom cả phản hồi. Ngắt rồi nối lại chỉ nhận sự kiện mới, không tạo lượt khác. Vượt hạn mức IP hoặc tài khoản trả `429` và `Retry-After`. Không ghi token hoặc nội dung vào log.
- [ ] Đóng tunnel, địa chỉ từ xa không còn phục vụ. Truy cập nội bộ vẫn dùng được. Không buộc mở tunnel để chạy CI hay để dùng trên laptop.

## Comments
