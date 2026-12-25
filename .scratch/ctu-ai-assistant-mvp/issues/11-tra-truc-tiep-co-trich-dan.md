# 11: Tra điều khoản và hỏi ngắn có trích dẫn từ Graph Release thử

Status: done

Blocked by: 10

Giai đoạn: P2

User story: 2, 3, 4, 5, 14, 30, 31, 36, 41

**Mục tiêu.** Cán bộ nhập số ký hiệu, điều khoản hoặc câu tiếng Việt đơn giản trên Web và nhận nguyên văn hoặc câu trả lời ngắn có thể đối chiếu ngay.

**Phạm vi.** FR-QA-01, FR-QA-03, FR-QA-04, FR-QA-08, FR-QA-11, FR-QA-14, FR-QA-20. Giới hạn ở căn cứ có phiên bản rõ tại `as_of`, không cần suy luận điều kiện. Kiểm với Graph Release thử đã kích hoạt, dùng lại cùng luồng cho 14. Giữ H1 và Answer Verifier bắt buộc ngay từ câu đầu (F-04, F-05).

**Chủ trì và giao diện.** `ai.planning` và `ai.retrieval` nhận yêu cầu qua `start_run`, `ai.answer` chuyển kết quả đã kiểm cho `conversations` và thẻ Citation trong `chat`. Dùng mẫu đọc có tham số của `graph`, giao dịch chỉ đọc, kiểm schema công cụ và hạn mức. Backend không truy vấn Neo4j.

**Seam kiểm thử.** Seam 1, REST + SSE và đọc lại tin nhắn. Dùng fixture cô lập đi qua job Builder, phê duyệt và kích hoạt đúng vai trò. PostgreSQL và Neo4j thật, adapter giả cho `ChatModelPort` và `EmbeddingPort`. Không thay Verifier hay bộ truy xuất.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 52 thẻ căn cứ, 55 chạm |
| Backend/Domain Owner | 11 tra trực tiếp và tạo Citation |
| Integration Owner | 11 nối kết quả đã kiểm với SSE, thẻ và tin lưu |
| Acceptance Owner | 11 · S1, chặn sai số, sai nghĩa và sai phiên bản |
| Dữ liệu và điều kiện kiểm | **Thử** · Builder, duyệt, kích hoạt. Chỉ giả lập port model. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [10](10-kich-hoat-va-rollback-release.md).
- Ticket phụ thuộc trực tiếp gồm [14](14-nghiem-thu-p2-tren-tap-that.md), [16](16-tim-bo-sung-bon-kenh.md), [17](17-hieu-luc-va-chuyen-tiep.md), [22](22-lich-su-va-xuat-hoi-thoai.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [52](52-ui-user.md), [55](55-ui-mobile.md).

Khi tải lại, đối chiếu thẻ Citation với phần đã kiểm, ID, thời điểm, phiên bản, nguyên văn và nguồn. 32 mở chi tiết.

## Tiêu chí nghiệm thu

- [x] Tra “Khoản 2 Điều 5” kèm số hiệu lấy đúng nguyên văn bằng Exact, không cần gọi mô hình sinh. Câu diễn đạt khác tìm được căn cứ bằng Vector đúng cấu hình embedding của release. Cả hai đi đường trực tiếp, không cần Planner.
- [x] Router ưu tiên quy tắc, khi cần dùng Local LLM theo F-01, kiểm đầu ra có cấu trúc bằng Pydantic. Nhận diện ý định theo nhiệm vụ, độ phức tạp, ngoài phạm vi và dữ kiện. Không ép câu nhiều ý định vào một đáp án ngắn.
- [x] Mỗi Claim dùng căn cứ đã đọc lại. Kiểm nguồn, hiệu lực, số, ngày và hỗ trợ ngữ nghĩa. Trước khi toàn bộ đạt chỉ thấy tiến trình, sau đó mới có `answer.delta`, `citations` và `run.completed` mang `ANSWERED`.
- [x] Hệ thống gắn trích dẫn theo `evidence_refs`. Tin nhắn lưu đúng Claim, định danh, số hiệu, tiêu đề, cơ quan ban hành văn bản, đơn vị pháp luật, phiên bản, nguyên văn, vị trí nguồn, `as_of` và `release_id`. Cấu trúc `unit_path` thật vẫn TBD.
- [x] Thử sai phiên bản, số liệu hoặc nghĩa. Không phát hay lưu bản nháp làm câu trả lời. Nguồn bắt buộc hoặc embedding cần dùng bị lỗi trả `UNAVAILABLE`, không suy diễn từ LLM, Internet hay staging.

## Comments

### 25/12/2026 · Triển khai và nghiệm thu trên Graph Release thử (PostgreSQL + Neo4j thật)

Nhánh `feat/11-direct-citation` từ `master` (`61f537d`). [Bằng chứng và ảnh nghiệm thu](../evidence/11/README.md) · [Hợp đồng SSE và Citation](../../../docs/API_DESIGN.md#43-các-loại-sự-kiện) · [Kiểm thử Seam 1](../../../tests/api/test_direct_citation.py).

- **AC1.** Tra `"Khoản 2 Điều 5"` (và `"Điều 5, khoản 2"`) kèm số hiệu `"01/2026/QĐ-ĐHCT"` qua mẫu đọc `exact_lookup` có tham số trong giao dịch chỉ đọc (`READ_ACCESS`) trả đúng nguyên văn phiên bản hiệu lực tại `as_of`, gọi `ChatModelPort` 0 lần và `EmbeddingPort` 0 lần. Câu diễn đạt khác đi `direct_retrieval` (không qua Planner), tìm căn cứ bằng index `unit_vector` với đúng `EmbeddingProfile` của release.
- **AC2.** `ai.planning` ưu tiên quy tắc (chào hỏi, ngoài phạm vi rõ, Exact, so sánh nhiều đơn vị), chỉ gọi `ChatModelPort.structured("router", ...)` khi cần và kiểm bằng Pydantic (`RouteClassification`, `extra="forbid"`, thử lại tối đa 1 lần khi sai schema). Phân biệt ý định theo nhiệm vụ, độ phức tạp, ngoài phạm vi và `slots`; câu nhiều ý định hoặc `complex` trả `ABSTAINED` (`needs_planner`), không ép vào đáp án ngắn.
- **AC3.** `ai.answer` chạy H1 và Answer Verifier bắt buộc: đọc lại `version_id` từ Neo4j, kiểm `release_id`, khớp `SourceFragment`, hiệu lực tại `as_of`, số liệu, ngày tháng và hỗ trợ ngữ nghĩa. Trước khi toàn bộ đạt chỉ phát `run.started` và `progress` (`understanding`, `retrieving`, `checking_validity`, [`generating`], `verifying`); đạt rồi mới lưu PostgreSQL và phát `answer.delta`, `citations`, `run.completed` (`ANSWERED`). Kiểm cả nối lại `Last-Event-ID`.
- **AC4.** Hệ thống tự dựng `Citation` từ căn cứ đã đọc lại theo `evidence_refs`, lưu mã hóa AES-GCM trong `app.messages.content` cùng `claims` và đối chiếu khớp qua `GET /conversations/{id}/messages` và thẻ `CitationCards` trong `Chat.tsx` (cả trực tiếp và sau F5). Cấu trúc `unit_path` thật giữ nguyên `TBD`.
- **AC5.** Thử riêng sai phiên bản (V1 hết hiệu lực), sai số, sai ngày, đúng số nhưng sai nghĩa, lỗi Answer Verifier, câu thừa không gắn Claim, tham chiếu lạ và sinh lại trong hạn mức; không bản nháp lỗi nào lọt ra SSE hay lịch sử lưu. Lỗi Neo4j, lỗi embedding, vector 0 hoặc lệch `EmbeddingProfile` trả `UNAVAILABLE` (`source_unavailable`); không suy diễn từ LLM hay đọc staging (cả khi chưa có active hoặc khi có bản R2 mới trên đích còn lại).

**Đạt 5/5 AC trong phạm vi dữ liệu thử.** Pytest **286/286** (669,19s), gồm 5 nhóm Ticket 11, 115 API, 86 Builder, 38 CI (import + quét image `api`/`proxy`), 42 Decision Policy. Ruff check/format, mypy strict (44 tệp), `uv lock --check`, OpenAPI/SDK, ESLint, TypeScript, Vite và Node unit tests **21/21** đạt. Playwright hồi quy `chat.spec.ts` + `production04.spec.ts` trên Compose thử (`VITE_UI_PREVIEW=0`) đạt **36/36**. Chromium kiểm thẻ Citation trên PostgreSQL + Neo4j thật đạt (desktop 1440×900, tablet 820×1180, mobile 390×844 và 320×640, không tràn ngang, khớp sau F5). Chưa dùng dataset thật hay Local LLM thật (thuộc 03, 12–14); mở chi tiết tệp nguồn thuộc 32.

### 25/12/2026 · Review độc lập và kiểm tra lại

- **Standards.** Sửa lỗi ngày xét, kiểm số và ngày, giới hạn công cụ, xử lý câu nhiều ý, kiểm tra đầu vào model và cách ly fixture. Review lại không còn lỗi chặn.
- **Spec Compliance.** Tái hiện qua REST, SSE và lịch sử. Khớp đúng release, nhãn phiên bản và nguyên văn, kể cả khoản được thay thế. Chặn Claim ngoài tập truy xuất, sai số, sai nghĩa và nguồn lỗi. Một Claim sai khiến toàn bộ bản nháp bị loại. Thẻ trực tiếp dùng ngày của server, khớp sau F5.
- **Đạt 5/5 AC trên dữ liệu thử.** Pytest 291/291, chạy lại riêng Ticket 11 trên bản sửa cuối 10/10. Playwright preview 221/221, Node 21/21. Chromium bản mặc định kiểm Exact và Vector ở bốn kích thước. Quality gate và audit đạt. [Bằng chứng sau review](../evidence/11/README.md#kiểm-lại-sau-review-độc-lập). Không dùng dataset hoặc model thật. Giữ phạm vi Ticket 16 và 17 cho giai đoạn sau.
