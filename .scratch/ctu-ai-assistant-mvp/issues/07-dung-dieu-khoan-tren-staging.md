# 07: Dựng lại điều khoản trên staging và đối chiếu với tệp nguồn

Status: done

Blocked by: 06

Giai đoạn: P2

User story: 41, 76, 81, 99, 106, 108, 109, 110, 111

**Mục tiêu.** Người chạy Builder đọc được kết quả ghi thử, lần từ một phiên bản điều khoản về đúng nguyên văn và dựng lại mà không nhân đôi dữ liệu.

**Phạm vi.** Một snapshot thử tối thiểu từ `Validated` qua `Planned`, `Writing` đến `Readback`. Giữ lịch sử và nguồn theo E-01, E-02, NFR-DT-01, NFR-DT-02. Schema vật lý, cách sinh ID và cấu hình index cuối vẫn TBD.

**Chủ trì và giao diện.** Builder `plan` và `writer` nhận đầu vào đã kiểm, trả GraphPlan và báo cáo staging qua registry. Dùng Neo4j Python Driver, File Storage theo SHA-256 và `EmbeddingPort` chung với API, một container embedding CPU trên laptop. Chi tiết lưu và tái dùng vector là PROPOSED.

**Seam kiểm thử.** Seam 2 với PostgreSQL và Neo4j thật qua testcontainers, tệp tạm, adapter embedding giả trả vector ổn định, sai chiều hoặc lỗi. So sánh staging, báo cáo và lượng nội dung phải nhúng giữa các lần dựng.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 53 đối chiếu, 54 tiến độ |
| Backend/Domain Owner | 07 Builder lập kế hoạch, ghi staging |
| Integration Owner | 07 nối đầu vào đã kiểm với ghi và đọc lại |
| Acceptance Owner | 07 · S2, chạy lại ổn định, sai chiều vector phải dừng |
| Dữ liệu và điều kiện kiểm | **Thử** · PostgreSQL, Neo4j và embedding giả. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [06](06-kiem-tra-snapshot-thu.md).
- Ticket phụ thuộc trực tiếp gồm [08](08-doi-chieu-quan-he-phap-ly.md), [09](09-xac-minh-va-phe-duyet-release.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [53](53-ui-legal-officer.md), [54](54-ui-admin.md).

07 xuất kết quả dựng và lỗi có nguồn qua registry. 09 kết luận về tính toàn vẹn. 35 đọc kết quả dựng để hiển thị, không tự suy tiến độ.

## Tiêu chí nghiệm thu

- [x] Phân giải trùng theo quy tắc. Một `LegalUnit` giữ định danh qua các phiên bản, số và nhãn đi theo `LegalUnitVersion`. Truy ra tác động tạo phiên bản hoặc lần ban hành gốc và `SourceFragment` đúng tệp, vị trí, nguyên văn. Không bắt buộc `DocumentVersion`.
- [x] Quyết định và quy chế kèm theo có định danh riêng, nối `PROMULGATES`, chung hồ sơ và tệp nhưng khác đoạn nguồn. Không bịa số hiệu. Hiệu lực riêng được ưu tiên, chỉ kế thừa có căn cứ, thiếu thì `UNKNOWN`.
- [x] Dựng lại cùng snapshot và cấu hình cho cùng định danh và plan hash, độc lập giờ chạy và ID job. Lưu phiên bản schema, fingerprint, ràng buộc, index và thông tin truy nguyên tới release, snapshot. Cấp sẵn một đơn vị có định danh thử để 09 xuất bản chiếu tối thiểu. Lịch sử tổ chức mở rộng ở 08.
- [x] Vector của phiên bản chỉ tái dùng khi hash nội dung, model, số chiều và chuẩn hóa khớp. Đổi model cần release mới. Sai số chiều hoặc lỗi nhúng làm build thất bại. Nội dung bị loại ở 06 không được nhúng, không có trong đồ thị hay index.
- [x] Kiểm GraphLock và phạm vi trước khi ghi. Chỉ một writer trên đích staging còn thuộc job, không active, không run giữ. Ghi theo lô có giao dịch, truy vấn có tham số và `MERGE` theo ID. Chưa đọc lại đủ node thì không ghi quan hệ. Lô lỗi được rollback, chạy lại sau gián đoạn kiểm lại quyền ghi, không trộn dữ liệu cũ hay chạm active.

## Comments

### 24/12/2026 · Nghiệm thu S2 trên dữ liệu thử

[Bằng chứng và lệnh chạy lại](../evidence/07/README.md) · [Kiểm thử staging](../../../tests/builder/test_staging.py) · [Hợp đồng job](../../../docs/API_DESIGN.md#tiếp-nhận-snapshot-thử-ở-ticket-06).

1. Gộp bản trùng, giữ ID khi đổi số. Đã lần từ hai phiên bản về lần ban hành hoặc sửa đổi đã xác minh, kiểm nguyên văn theo SHA-256, trang và offset. Không kéo dài hiệu lực qua khoảng trống.
2. Quyết định và quy chế chung hồ sơ, tệp, khác ID và đoạn. Đã kiểm PROMULGATES, số hiệu để trống, căn cứ riêng, kế thừa và UNKNOWN.
3. Hai job cùng snapshot giữ ID và plan hash, riêng release. Đã đọc lại ràng buộc, index, nguồn, manifest và Organization thử.
4. Số nội dung nhúng mới qua sáu lượt là 2, 0, 1, 2, 2, 2. Loại bản hạn chế và chưa rõ quyền. Sai chiều, thiếu vector, lỗi adapter hoặc sai profile đều Failed trước khi ghi đồ thị.
5. Đã kiểm tranh GraphLock, quyền sau gián đoạn, đích active, run giữ, sai database và rollback lô lỗi. Xóa thử một node giữa các lô khiến job dừng với 0 quan hệ. Dựng lại đủ 1.158 node và 3.081 quan hệ, dùng lại 385 vector.

Đã tự review và rà độc lập theo quy ước repo, spec. Review độc lập lần cuối sửa số vector tái dùng khi trùng nguyên văn và thêm ca CI cho chốt đọc lại node. Pytest 240/240, gồm Builder 45/45. Ruff, mypy, SDK, build Web, ESLint và Node 21/21 qua. Dừng tại Readback. Chưa kiểm dataset thật, model thật hoặc phát hành.
