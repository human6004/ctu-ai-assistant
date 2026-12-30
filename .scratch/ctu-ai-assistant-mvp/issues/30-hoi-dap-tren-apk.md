# 30: Đăng nhập và gửi câu hỏi từ APK Android

Status: done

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

- [x] Cùng APK đổi được địa chỉ máy chủ thử mà không build lại, không chuyển thông tin xác thực cũ sang máy chủ khác. Địa chỉ lỗi báo rõ, không âm thầm kết nối đích khác.
- [x] Đăng nhập, thông báo lần đầu và hồ sơ nhất quán với Web. Phiên lưu trong kho bảo mật hệ điều hành, không để token trong Web Storage hoặc log. Đăng xuất rồi mở lại không dùng được phiên vừa thu hồi.
- [x] Cả ba vai trò xem tiến trình và nhận cùng kết quả an toàn qua API. Mobile ẩn toàn bộ khu vực pháp chế và quản trị. Không gọi thẳng model, worker hoặc cơ sở dữ liệu.

## Comments

23/12/2026 · Bắt đầu trên `204b6a9`, 02 đã hoàn thành. Tác giả duyệt [phương án A](../evidence/30/design.md). Giữ refresh token ở native. Bằng chứng APK tách khỏi Playwright.

### 23/12/2026 · Nghiệm thu trên Android Emulator

- [Ma trận AC và ảnh APK](../evidence/30/README.md) · [Thiết kế](../evidence/30/design.md) · [Review](../evidence/30/review.md) · [Build và cài lại](../evidence/30/build.md).
- AC1 đạt. Cùng APK đổi hai máy chủ HTTPS độc lập, gồm khi A ngoại tuyến còn phiên. Không mang bí mật cũ. Từ chối HTTP, lỗi kết nối và chứng chỉ không tin cậy. Kiểm rollback khi ghi đích lỗi.
- AC2 đạt. Kiểm tài khoản, thông báo lần đầu, hồ sơ, đổi mật khẩu, xoay phiên, kho Keystore, đăng xuất và mở lại. Ẩn hồ sơ khi khóa hoặc đổi vai trò. Dò log và Web Storage theo mẫu thử.
- AC3 đạt. Ba vai trên APK, 3/3 phương thức instrumentation mỗi vai. Tiến trình, câu trả lời an toàn, nối lại SSE và Dừng. REST qua proxy kiểm đối soát, không trùng và giới hạn Mobile. Chỉ dùng adapter thử 02/04.
- Pytest 151/151, Node 21/21, preview 221/221, production đủ 29 ca theo nhóm sau kiểm lại. Nhóm Audit Log gặp lỗi proxy một lần, chạy riêng 7/7. Một lượt đổi đích chờ quá 20 giây, chạy lại trực tuyến và ngắt mạng đều đạt. Không tăng timeout. Gradle debug, JUnit 2/2, lint 0 lỗi, 11 cảnh báo. Standards và Spec Compliance đã rà lại, không còn P2 được báo.
- Không kiểm máy vật lý. Giữ phạm vi liên thông của 39 và kiểm an toàn hệ thống của 47. Không thay đổi ownership, dependency hay quyết định còn mở.

23/12/2026 · [Kiểm lại trước PR](../evidence/30/README.md#kiểm-lại-trước-pr-ngày-23122026). Giữ 3/3 AC. Hai reviewer độc lập kiểm lại bản sửa xác thực logout Android, thời hạn mạng trước ghi kho, icon và tài liệu. Không còn Blocking, Major, P1 hoặc P2 thuộc 30. Pytest 153/153, Node 21/21, preview 221/221, production hai đợt 29/29 và lặp riêng 4/4 ca proxy. Build sạch đạt, JUnit 4/4, APK cuối trên AVD API 36 đạt 9/9 theo ba vai. [Lint và review](../evidence/30/review.md) ghi 0 lỗi, 10 cảnh báo tại worktree và 9 trên bản sạch. Chưa tái hiện hai lỗi gián đoạn. Không thay timeout kiểm thử.
