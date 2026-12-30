# 43: Chạy một câu hỏi độc lập trên release và cấu hình cố định

Status: ready-for-agent

Blocked by: 42

Giai đoạn: P6

User story: 36, 58, 61, 113, 114, 115

**Mục tiêu.** Tác giả truyền một câu hỏi tự soạn, release, ngày xét và cấu hình, nhận kết quả cùng vết kỹ thuật để tích hợp công cụ offline sau.

**Phạm vi.** Chỉ điểm tích hợp của spec và EVALUATION §2. Không endpoint public, không giao diện chấm, bộ câu hỏi, rubric, benchmark, ablation hoặc cổng điểm release. Các nội dung này DEFERRED. Không dùng lịch sử hay memory cá nhân.

**Chủ trì và giao diện.** `ai.offline` gọi cùng runtime và công cụ đọc đã đăng ký trên đích phục vụ đã chuẩn bị, không tạo luồng tài khoản. Nhận `release_id`, `as_of`, cấu hình và câu hỏi độc lập.

**Seam kiểm thử.** Seam 1 và 2. Dựng, duyệt, kích hoạt fixture và kiểm hành vi runtime qua REST + SSE. Kiểm bổ trợ bằng một lần gọi interface Python công khai trong module với cùng đầu vào, không thêm API test.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | — |
| Backend/Domain Owner | 43 interface Python gọi runtime |
| Integration Owner | 43 ghép câu hỏi độc lập với đích và cấu hình cố định |
| Acceptance Owner | 43 · S1+S2 và gọi Python, không phát sinh dữ liệu cá nhân |
| Dữ liệu và điều kiện kiểm | **Thử** · release đã duyệt, cấu hình cố định. Không làm benchmark. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [42](42-giam-sat-tu-vet-run.md).
- Không có ticket phụ thuộc trực tiếp.

## Tiêu chí nghiệm thu

- [ ] Đúng release thì nhận quyết định, kết quả đã qua H1 nếu có câu trả lời, Citation và vết đủ trường tương ứng với 42. Giữ đúng mốc và cấu hình được chỉ định dù mặc định khác. Thử lại với adapter giả có kết quả xác định.
- [ ] Yêu cầu sai release hoặc đích không sẵn sàng trả không khả dụng. Không đọc staging, tự đổi active hoặc âm thầm đổi cấu hình. Run đang chạy không trộn hai release.
- [ ] Không cần phiên, hồ sơ hay hội thoại đã có. Thay dữ liệu cá nhân của một tài khoản không thay kết quả. Sau khi chạy không phát sinh tin nhắn, phản hồi, checkpoint hay mục memory trong tài khoản người dùng.

## Comments
