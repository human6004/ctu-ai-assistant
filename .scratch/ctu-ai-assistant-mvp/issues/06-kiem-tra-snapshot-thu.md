# 06: Gửi snapshot thử và nhận báo cáo tiếp nhận

Status: done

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

- [x] Hai vai trò nghiệp vụ tạo được job (FR-LO-09, C-06). USER bị từ chối. Server chọn đích staging và chụp cấu hình, không nhận đường dẫn hoặc đích tùy ý. Audit ghi người, thời điểm, đối tượng, kết quả và `request_id`.
- [x] Hai worker tranh cùng job chỉ một nhận việc. Đề xuất dùng `FOR UPDATE SKIP LOCKED` trong giao dịch ngắn với quyền tối thiểu, không giữ khóa hàng suốt quá trình dựng.
- [x] Snapshot hợp lệ chuyển `Draft → Validated`. Sai hash, thiếu thông tin bắt buộc, tham chiếu hỏng hoặc khoảng thời gian đảo ngược trả lỗi định vị được theo bản ghi và `Failed`. Giữ nguyên nguồn và release đang phục vụ.
- [x] Theo K-19 và ADR-0002, chỉ cho qua nội dung được phổ biến cho toàn bộ người dùng. Tách bản ghi hạn chế hoặc chưa rõ quyền khỏi lỗi hợp đồng. Chỉ giữ metadata ở registry nếu được phép công bố, nếu không thì bỏ hẳn. Không tạo ACL văn bản.
- [x] Không đưa dữ liệu cá nhân, hội thoại, memory hoặc phản hồi vào đầu vào đồ thị (NFR-DT-03). Fixture và kho test tách khỏi kết nối, volume, bản lưu, image và môi trường phục vụ. Không gửi Cloud API.

## Comments

### 23/12/2026 · Nghiệm thu trên snapshot giả lập

[Ma trận AC, báo cáo mẫu và cách chạy lại](../evidence/06/README.md) · [Test REST và PostgreSQL](../../../tests/builder/test_intake.py) · [API](../../../docs/API_DESIGN.md#tiếp-nhận-snapshot-thử-ở-ticket-06).

1. ADMIN, LEGAL_OFFICER tạo job 202. USER bị chặn 403. Server chọn staging, chụp hash và phiên bản kiểm tra. Đối chiếu audit theo `X-Request-ID`, ép lỗi audit không để lại job.
2. Hai worker dùng hai kết nối PostgreSQL, chỉ một nhận job. Lấy lại khóa hàng bằng NOWAIT trong lúc kiểm. Role Builder không đọc được tài khoản và hội thoại, không sửa được đích.
3. Snapshot đúng đi từ Draft đến Validated. Bốn nhóm lỗi gốc đều trả Failed và chỉ rõ bản ghi. Đối chiếu tệp nguồn và con trỏ active trước, sau.
4. Loại theo quyền trước khi kiểm nội dung. Chỉ giữ metadata được phép, báo vị trí tham chiếu cần bỏ. Đối chiếu báo cáo API với JSONB.
5. Chặn trường dữ liệu riêng, dùng testcontainers và thư mục tạm. Đã quét image, không dùng Cloud API hoặc dataset thật.

### 23/12/2026 · Review cuối và kiểm tra hồi quy

Đạt 5/5 AC trên fixture. Đã chặn khóa JSON trùng khiến quyền khai báo sau ghi đè quyền trước, chặn tự đổi số thành ngày pháp lý và làm rõ đối tượng audit khi lỗi 422. Hai hướng Standards và Spec Compliance đã kiểm lại bản sửa. Qua 12 vòng hai phiên tranh cùng đích và hai worker nhận việc.

Builder 18/18, pytest 171/171, Node 21/21, Playwright preview 221/221 và production 30/30. Lệnh cũ chọn ba tệp nên chỉ chạy 15 ca. Đã chạy lại đủ 29 ca Ticket 30 và ca audit mới của 06. Ruff, mypy, lint, sinh SDK và build Web qua. [Kết quả và lệnh chạy](../evidence/06/README.md#kiểm-tra-hồi-quy). B-01 vẫn TBD. Chưa triển khai 07, 12, 35.
