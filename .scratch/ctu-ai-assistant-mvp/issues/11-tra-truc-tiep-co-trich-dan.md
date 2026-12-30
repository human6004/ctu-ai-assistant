# 11: Tra điều khoản và hỏi ngắn có trích dẫn từ Graph Release thử

Status: ready-for-agent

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

- [ ] Tra “Khoản 2 Điều 5” kèm số hiệu lấy đúng nguyên văn bằng Exact, không cần gọi mô hình sinh. Câu diễn đạt khác tìm được căn cứ bằng Vector đúng cấu hình embedding của release. Cả hai đi đường trực tiếp, không cần Planner.
- [ ] Router ưu tiên quy tắc, khi cần dùng Local LLM theo F-01, kiểm đầu ra có cấu trúc bằng Pydantic. Nhận diện ý định theo nhiệm vụ, độ phức tạp, ngoài phạm vi và dữ kiện. Không ép câu nhiều ý định vào một đáp án ngắn.
- [ ] Mỗi Claim dùng căn cứ đã đọc lại. Kiểm nguồn, hiệu lực, số, ngày và hỗ trợ ngữ nghĩa. Trước khi toàn bộ đạt chỉ thấy tiến trình, sau đó mới có `answer.delta`, `citations` và `run.completed` mang `ANSWERED`.
- [ ] Hệ thống gắn trích dẫn theo `evidence_refs`. Tin nhắn lưu đúng Claim, định danh, số hiệu, tiêu đề, cơ quan ban hành văn bản, đơn vị pháp luật, phiên bản, nguyên văn, vị trí nguồn, `as_of` và `release_id`. Cấu trúc `unit_path` thật vẫn TBD.
- [ ] Thử sai phiên bản, số liệu hoặc nghĩa. Không phát hay lưu bản nháp làm câu trả lời. Nguồn bắt buộc hoặc embedding cần dùng bị lỗi trả `UNAVAILABLE`, không suy diễn từ LLM, Internet hay staging.

## Comments
