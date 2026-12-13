# 30: Đăng nhập và gửi câu hỏi từ APK Android

Status: ready-for-agent

Blocked by: 02

Giai đoạn: P5

User story: 1, 3, 35, 59, 63, 65, 66, 70, 87

**Mục tiêu.** Cài APK trực tiếp, chọn địa chỉ Backend và hỏi Trợ lý bằng tài khoản đã có trên Web.

**Phạm vi.** FR-US-07, D-05, D-07, J-02. Đóng gói cùng ứng dụng React bằng Capacitor. Phần riêng cho Mobile giới hạn ở cấu hình, phiên và tích hợp nền tảng. Không làm iOS, cửa hàng ứng dụng hay cập nhật tự động.

**Chủ trì và giao diện.** `app` lấy địa chỉ từ cấu hình, `transport` dùng cùng OpenAPI và SSE. Tận dụng plugin lưu trữ bảo mật dựa trên Android Keystore (PROPOSED).

**Seam kiểm thử.** Seam 1. REST và SSE với adapter chat giả. Bổ trợ bằng cài APK trên thiết bị hoặc trình giả lập, mở lại ứng dụng và kiểm phiên.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 51 khung, 52 chat, 55 cấu hình và chạm |
| Backend/Domain Owner | 01 xác thực, 02 chat, 30 cấu hình và phiên Android |
| Integration Owner | 30 nối Capacitor với REST/SSE của 01–02 |
| Acceptance Owner | 30 · S1 + APK, đổi máy chủ, không chuyển bí mật cũ |
| Dữ liệu và điều kiện kiểm | **Thử** · cài APK trên máy hoặc giả lập, adapter chat giả. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [02](02-hoi-dap-dau-tien.md).
- Ticket phụ thuộc trực tiếp gồm [39](39-dong-bo-web-android.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [51](51-khung-ung-dung-va-dieu-huong.md), [52](52-ui-user.md), [55](55-ui-mobile.md).

Dùng UI chung 55. Kiểm cài và mở lại APK, đổi máy chủ, ẩn quản trị, không mang token hoặc dữ liệu phiên cũ.

## Tiêu chí nghiệm thu

- [ ] Cùng APK đổi được địa chỉ máy chủ thử mà không build lại, không chuyển thông tin xác thực cũ sang máy chủ khác. Địa chỉ lỗi báo rõ, không âm thầm kết nối đích khác.
- [ ] Đăng nhập, thông báo lần đầu và hồ sơ nhất quán với Web. Phiên lưu trong kho bảo mật hệ điều hành, không để token trong Web Storage hoặc log. Đăng xuất rồi mở lại không dùng được phiên vừa thu hồi.
- [ ] Cả ba vai trò xem tiến trình và nhận cùng kết quả an toàn qua API. Mobile ẩn toàn bộ khu vực pháp chế và quản trị. Không gọi thẳng model, worker hoặc cơ sở dữ liệu.

## Comments
