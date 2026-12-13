# 06: Gửi snapshot thử và nhận báo cáo tiếp nhận

Status: ready-for-agent

Blocked by: 01

Giai đoạn: P2

User story: 81, 87, 99, 105, 106, 110

**Mục tiêu.** LEGAL_OFFICER hoặc ADMIN yêu cầu dựng Graph Release, theo dõi job và biết bản ghi nào cần sửa, bản ghi nào bị loại vì quyền sử dụng.

**Phạm vi.** Từ yêu cầu đã xác thực đến `Validated` hoặc `Failed` trên fixture giả lập. Dùng adapter test theo khái niệm của KG_BUILDER §3 (PROPOSED). Không ấn định hợp đồng thật B-01, không mở upload.

**Chủ trì và giao diện.** Backend `releases` tạo job trong registry PostgreSQL. Builder worker riêng nhận việc qua registry, đọc snapshot bất biến qua `files`, trả tiến độ và báo cáo. Người gửi xem kết quả qua API của backend. Không có HTTP API của Builder (ADR-0004).

**Seam kiểm thử.** Seam 1 kiểm quyền và kết quả qua REST. Seam 2 đưa job qua PostgreSQL thật trong testcontainers, dùng File Storage tạm và registry cô lập. Hủy môi trường sau test.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 53 job, 54 tác vụ qua 35 |
| Backend/Domain Owner | 06 releases, registry và tiếp nhận snapshot |
| Integration Owner | 06 nối API với worker qua job PostgreSQL |
| Acceptance Owner | 06 · S1+S2, tranh job, loại bản ghi sai quyền |
| Dữ liệu và điều kiện kiểm | **Thử** · snapshot, hai worker, PostgreSQL và tệp tạm. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [01](01-dang-nhap-web.md).
- Ticket phụ thuộc trực tiếp gồm [07](07-dung-dieu-khoan-tren-staging.md), [12](12-tiep-nhan-snapshot-that.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [53](53-ui-legal-officer.md), [54](54-ui-admin.md).

Dùng chung ID job và lý do lỗi trên hai giao diện. 35 nối trạng thái bản dựng và log kỹ thuật theo quyền. 12 thay đầu vào thử bằng bản bàn giao được phép.

## Tiêu chí nghiệm thu

- [ ] Hai vai trò nghiệp vụ tạo được job (FR-LO-09, C-06). USER bị từ chối. Server chọn đích staging và chụp cấu hình, không nhận đường dẫn hoặc đích tùy ý. Audit ghi người, thời điểm, đối tượng, kết quả và `request_id`.
- [ ] Hai worker tranh cùng job chỉ một nhận việc. Đề xuất dùng `FOR UPDATE SKIP LOCKED` trong giao dịch ngắn với quyền tối thiểu, không giữ khóa hàng suốt quá trình dựng.
- [ ] Snapshot hợp lệ chuyển `Draft → Validated`. Sai hash, thiếu thông tin bắt buộc, tham chiếu hỏng hoặc khoảng thời gian đảo ngược trả lỗi định vị được theo bản ghi và `Failed`. Giữ nguyên nguồn và release đang phục vụ.
- [ ] Theo K-19 và ADR-0002, chỉ cho qua nội dung được phổ biến cho toàn bộ người dùng. Tách bản ghi hạn chế hoặc chưa rõ quyền khỏi lỗi hợp đồng. Chỉ giữ metadata ở registry nếu được phép công bố, nếu không thì bỏ hẳn. Không tạo ACL văn bản.
- [ ] Không đưa dữ liệu cá nhân, hội thoại, memory hoặc phản hồi vào đầu vào đồ thị (NFR-DT-03). Fixture và kho test tách khỏi kết nối, volume, bản lưu, image và môi trường phục vụ. Không gửi Cloud API.

## Comments
