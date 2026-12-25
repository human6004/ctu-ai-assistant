# 10: Đổi Graph Release và rollback khi vẫn có lượt đang chạy

Status: done

Blocked by: 02, 09

Giai đoạn: P2

User story: 51, 84, 91, 92, 93, 94, 109, 110

**Mục tiêu.** ADMIN chuyển sang release đã duyệt hoặc quay lại bản trước. Lượt đã bắt đầu tiếp tục trên đúng bản cũ, lượt mới nhận bản vừa kích hoạt.

**Phạm vi.** J6, FR-AD-06, NFR-DT-04 và R1' theo ADR-0005. Dùng hai instance Neo4j Community. Cách bật, tắt đích là PROPOSED. Không cho client chỉ định đích, nhận kết nối hoặc điều khiển Docker.

**Chủ trì và giao diện.** Backend `releases` nhận lệnh REST và điều khiển con trỏ PostgreSQL. `conversations` giữ, nhả đích qua registry, truyền tham chiếu cho AI trong tiến trình. Bản chiếu tổ chức do Builder xuất. Backend không truy vấn Neo4j.

**Seam kiểm thử.** Seam 1 qua REST và SSE thật, dùng adapter chat giả giữ chậm một lượt. Seam 2 dựng hai release thử trên hai Neo4j và PostgreSQL thật, adapter embedding giả. Quan sát ID release ở hai lượt, trạng thái job và bản chiếu sau mỗi lần chuyển. Dùng bản chiếu tối thiểu của 07 và 09, chưa cần lịch sử tổ chức ở 08.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 54 lệnh ADMIN, 53 danh sách chung |
| Backend/Domain Owner | 10 con trỏ release, giữ đích và bản chiếu |
| Integration Owner | 10 nối registry với run, đổi đích và rollback |
| Acceptance Owner | 10 · S1+S2, run cũ giữ đích, bản chiếu đổi đúng |
| Dữ liệu và điều kiện kiểm | **Thử** · hai Neo4j, hai release, adapter giữ chậm. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [02](02-hoi-dap-dau-tien.md), [09](09-xac-minh-va-phe-duyet-release.md).
- Ticket phụ thuộc trực tiếp gồm [11](11-tra-truc-tiep-co-trich-dan.md), [35](35-dieu-hanh-release-tren-web.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [53](53-ui-legal-officer.md), [54](54-ui-admin.md).

## Tiêu chí nghiệm thu

- [x] Chỉ ADMIN kích hoạt `Approved → Active` và rollback `Retired → Active`. Từ chối LEGAL_OFFICER, USER, trạng thái sai, đích chưa sẵn sàng hoặc lệch descriptor. Một ADMIN có thể vừa duyệt vừa kích hoạt, mỗi bước ghi riêng người và thời điểm vào descriptor và audit.
- [x] Chuyển con trỏ, đưa active cũ về `Retired`, cập nhật bản chiếu tổ chức đúng `org_id` và audit nhất quán. Lỗi giữa chừng giữ bản cũ. Không ghi đè lịch sử hay sửa nội dung release. Giữ descriptor mọi release.
- [x] Nhận run đồng thời với chuyển đích vẫn ghim một `release_id`, instance và cấu hình embedding suốt lượt. SSE và kết quả lưu khớp nhau. Lượt mới dùng active mới. Kiểm thêm trường hợp tra cứu độc lập ở 32.
- [x] Không cấp đích cho build hoặc tắt khi còn người đọc, kể cả run chờ làm rõ khi có luồng đó. Nhả khi kết thúc. Kiểm thêm hủy, hết hạn và dọn lượt chờ ở 19, 25. Khi không cần build hay rollback và hết người đọc, tắt đích rảnh, giữ volume.
- [x] Rollback nhanh bật lại instance trước còn nguyên, kiểm sẵn sàng và chuyển lại không qua Builder. Ghi thời gian thực tế và đánh dấu các câu trả lời theo release lỗi. Đích đã ghi đè không được chuyển nhầm, phải dựng lại và xác minh từ snapshot còn lưu.

## Comments

### 25/12/2026 · Kiểm tra trên hai Neo4j Community và PostgreSQL thật

Nhánh `codex/10-release` từ master `c0e923d` (#31). [Bằng chứng và cách chạy](../evidence/10/README.md) · [REST](../../../docs/API_DESIGN.md#chuyển-graph-release-ở-ticket-10) · [Kiểm thử](../../../tests/builder/test_release.py).

- **AC1.** Chỉ ADMIN được đổi đích. Kiểm trạng thái, định danh DB và hash đồ thị. Kiểm lại `graph_targets.job_id` dưới GraphLock, kể cả khi job mới chưa ghi Neo4j. Giữ hai dấu duyệt và kích hoạt riêng.
- **AC2.** Con trỏ, trạng thái, lịch sử, bản chiếu theo `org_id` và audit cùng giao dịch. Ép audit lỗi giữ nguyên active và bản chiếu cũ.
- **AC3.** Gửi câu hỏi và kích hoạt đồng thời. Lượt cũ giữ blue, lượt xếp hàng mới nhận green. Đúng embedding, ID ở AI, SSE, GET run và lịch sử. Gửi lại cùng khóa trả lượt ban đầu.
- **AC4.** Chặn cấp đích khi còn người đọc hoặc đang xử lý hủy. Tắt instance sau khi nhả, giữ dữ liệu. Thử sai cấu hình container và dọn sau build lỗi.
- **AC5.** Bật lại bản trước không qua Builder. Đo 14,20 giây từ đầu giao dịch kiểm đích đến dấu đổi con trỏ khi khởi động lạnh. Chậm hơn kỳ vọng của story 92, ghi ở [K-21](../../../docs/OPEN_QUESTIONS.md#k1-mâu-thuẫn-giữa-các-yêu-cầu) (TBD, chờ tác giả). Lịch sử đánh dấu câu trả lời theo release bị rút. Sau khi cấp lại đích, ID cũ bị chặn. Snapshot được dựng và xác minh thành bản mới.

Giữ cách bật tắt ở PROPOSED. Dùng dữ liệu tổng hợp, không dùng model thật. Tra cứu riêng ở 32, làm rõ và dọn lượt chờ ở 19, 25, thao tác Web ở 35.

**Đạt 5/5 AC trong phạm vi thử.** Pytest 281/281, gồm 10 ca Ticket 10. Chromium Audit Log 11/11, Node 21/21. Ruff, mypy strict, ESLint, OpenAPI, SDK, TypeScript và Vite qua. Lượt cuối đo toàn yêu cầu rollback qua TestClient 17,40 giây, gồm cả dọn đích. Chưa thử toàn bộ Web, APK, dữ liệu thật hay triển khai.

### Review độc lập trước merge

Standards và Spec chạy song song, không có Blocking. Đã chuyển việc nhả `draining` vào registry, làm rõ 409 khi đích bận, bổ sung mã lỗi trong API_DESIGN, thêm kiểm thử release thiếu `graph_hash` và quyền Builder. Ghi K-21 về thời gian rollback, không đổi R1'. Chạy lại: pytest 281/281 trong 665 giây, Ticket 10 là 10/10, rollback 19,06 giây. Ruff, mypy strict, ESLint, OpenAPI, SDK, Vite và Node 21/21 qua. [Chi tiết](../evidence/10/README.md#review-độc-lập).

Hậu kiểm sau squash merge #32: CI push trên master lỗi 5 ca cuối của `test_release.py` vì 429. Fixture `web` của Builder dùng hạn mức mặc định 120 yêu cầu mỗi IP mỗi phút, dùng chung cho cả module, nên runner CI nhanh hơn máy thử chạm hạn mức. Nâng hạn mức trong fixture như `tests/fakes/service.py`, hạn mức thật vẫn kiểm ở `tests/api/test_identity.py`. Builder 86/86 trên máy thử.
