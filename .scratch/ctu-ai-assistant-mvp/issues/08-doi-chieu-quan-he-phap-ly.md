# 08: Lần theo tác động và phát hiện quan hệ chưa xác minh

Status: done

Blocked by: 07

Giai đoạn: P2

User story: 8, 24, 26, 37, 38, 73, 74, 75, 76, 78, 107, 108, 112

**Mục tiêu.** Người rà soát theo dõi được nguồn và đích của một thay đổi, quy định nào bị tác động và liên kết nào cần xác minh trước khi dùng.

**Phạm vi.** Mở rộng job trên fixture từ điều khoản tới quan hệ và báo cáo đối chiếu. Áp dụng toàn bộ ánh xạ E-04 theo KG_BUILDER §3.2, các khái niệm E-05, E-06, E-08, B-08 và B-10. Cách biểu diễn vật lý là PROPOSED. Không bắt buộc mã hóa điều kiện, gợi ý phân giải thực thể bằng LLM hay dựng quy trình nâng cao (EXPERIMENTAL hoặc P7).

**Chủ trì và giao diện.** Builder `plan` ánh xạ, `writer` ghi staging, `verify` xuất đối chiếu qua registry. Mẫu đọc đã đăng ký trong `graph` dùng chung cho xác minh và tra cứu sau phát hành. API không đọc staging trực tiếp.

**Seam kiểm thử.** Seam 2 với job, fixture có thay đổi và thiếu nguồn, PostgreSQL và Neo4j thật, tệp tạm, adapter embedding giả. Đối chiếu riêng dữ liệu có nguồn, dữ liệu dẫn xuất và danh sách chờ xác minh.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 53 quan hệ qua 34 |
| Backend/Domain Owner | 08 ánh xạ quan hệ, mẫu đọc đăng ký |
| Integration Owner | 08 nối quan hệ, truy vấn và báo cáo staging |
| Acceptance Owner | 08 · S2, tám tác động, tám truy vấn, nguồn |
| Dữ liệu và điều kiện kiểm | **Thử** · thay đổi có nguồn, thiếu nguồn và nhãn gốc. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [07](07-dung-dieu-khoan-tren-staging.md).
- Ticket phụ thuộc trực tiếp gồm [13](13-anh-xa-van-ban-that.md), [16](16-tim-bo-sung-bon-kenh.md), [17](17-hieu-luc-va-chuyen-tiep.md), [34](34-doi-chieu-va-xac-minh.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [53](53-ui-legal-officer.md).

## Tiêu chí nghiệm thu

- [x] Phân biệt `BASED_ON`, `CITES`, `GUIDES`, `CONSOLIDATES` và `TransitionRule`. Hợp nhất không tự đổi hiệu lực. Nhãn chưa phân loại giữ `source_label`, vị trí không khớp để `UNDETERMINED`, cảnh báo và không suy luận hiệu lực.
- [x] Kiểm đủ `AMEND`, `SUPPLEMENT`, `REPLACE`, `REPEAL`, `EXPIRE`, `SUSPEND`, `RESUME`, `CORRECT` trên phạm vi `DOCUMENT` hoặc `UNIT` thích hợp. Có ca hết hạn không có văn bản khác, nhiều lần tạm ngưng và đính chính chưa đủ căn cứ thay đổi nội dung.
- [x] Thay đổi nội dung chỉ gắn `TERMINATES` hoặc `PRODUCES` khi đã xác minh. Bãi bỏ không tự tạo phiên bản mới. Giữ nguyên văn gốc và sửa đổi khi bản ghép chưa xác minh. Cạnh dẫn xuất truy được quy tắc sinh và không làm căn cứ trực tiếp.
- [x] Truy được đối tượng nhiều chiều và điều kiện nguyên văn có nguồn theo phiên bản, lịch sử đổi tên, tách, nhập đơn vị và chức năng tại ngày xét. Nhãn đối tượng cấp văn bản chỉ để ưu tiên. Đề xuất của Local LLM chưa xác minh không dùng để kết luận.
- [x] Quy trình có phiên bản và nguồn, chỉ tách bước khi có căn cứ rõ. Phân biệt phụ lục quy định với `Form` có tệp, hiệu lực, phiên bản và thay thế riêng. Kiểm `APPEARS_IN`, `ATTACHED_TO`, `ISSUES_FORM`, `USES_FORM` và chỉ dùng `REQUIRES_FORM` khi có căn cứ bắt buộc. Cảnh báo biểu mẫu chưa rõ nguồn hoặc hiệu lực.
- [x] Chạy đủ 8 câu hỏi năng lực của KNOWLEDGE_GRAPH §9 trên staging có đủ quan hệ bằng mẫu đọc đăng ký, không cần LLM. Đối chiếu phiên bản và nguồn tạo, tác động, căn cứ, đối tượng và đơn vị, trách nhiệm từng bước, quy định chung và riêng, chuyển tiếp, chức năng theo ngày. Các mẫu này dùng lại được cho báo cáo 09 và tập thật 14.

## Comments

### 24/12/2026 · Nghiệm thu Seam 2 trên fixture

Đạt 6/6 AC trên nhánh `codex/08-relations`, từ master `384dbe1` đã có 06 và 07. [Bằng chứng và lệnh chạy lại](../evidence/08/README.md) · [Kiểm thử job](../../../tests/builder/test_staging.py) · [Mẫu đọc](../../../src/ctu_assistant/graph/queries.py).

- AC1–3. Kiểm ánh xạ E-04, 8 loại tác động, nguyên văn và lịch sử phiên bản. Tách quan hệ có nguồn, cạnh dẫn xuất và cảnh báo chờ xác minh trong `staging.relations`.
- AC4–5. Kiểm đối tượng, điều kiện, lịch sử đơn vị và chức năng theo ngày. Kiểm bước có căn cứ, phụ lục, tệp và phiên bản biểu mẫu, chỉ gắn bắt buộc khi có nguồn.
- AC6. Đối chiếu 8/8 câu hỏi năng lực trên staging bằng mẫu đọc đăng ký. PostgreSQL và Neo4j thật trong container tạm, embedding giả, không cần LLM.
- Chạy riêng 10/10 ca 08. Pytest 250/250 gồm Builder 55/55. Ruff, format, mypy, ESLint, OpenAPI, SDK, TypeScript, Vite và Node 21/21 qua. Không đổi UI, không chạy Playwright hoặc APK.

Dừng tại Readback. Chưa dùng dataset thật hay model local, chưa triển khai 09. Schema vật lý vẫn PROPOSED, B-01 vẫn TBD.

### 24/12/2026 · Review độc lập Standards và Spec

Hai subagent rà song song trên diff từ `384dbe1`. [Chi tiết và cách xử lý](../evidence/08/README.md#review-độc-lập).

- Vòng 1 phát hiện bãi bỏ điều khoản chưa xác minh nội dung không vào danh sách chờ. Đã sửa bằng TDD, bổ sung kiểm hướng, ngày và nguồn của lịch sử đơn vị. Sửa thêm thứ tự `model_config`, định tuyến READ khi đọc lại và bảng trạng thái tracker.
- Ghi giới hạn đã xác minh. Chọn phiên bản theo tác động cấp văn bản thuộc 17, thống nhất `org_id` thuộc 13, kết luận đạt hoặc chưa kiểm của 8 câu hỏi thuộc 09.
- Vòng 2 cả hai trục APPROVE. Pytest 250/250, gồm 10/10 ca 08 và 37/37 ca staging. Ruff, format, mypy, ESLint, OpenAPI, SDK, Vite và Node 21/21 qua.
