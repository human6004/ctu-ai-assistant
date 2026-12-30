# Hiệu năng và khả năng chịu tải

Trạng thái: **DRAFT** · Nhãn trạng thái theo [README](../README.md#quy-ước-trạng-thái-quyết-định).

> Tài liệu này **không đặt chỉ tiêu hiệu năng** và không giả định cấu hình phần cứng (CONFIRMED). Chỉ tiêu sẽ được đặt sau khi có thông tin hạ tầng, số người dùng dự kiến và kết quả đo baseline.

## 1. Chỉ số cần đo

| Chỉ số | Định nghĩa | Ghi chú |
|---|---|---|
| Thời gian tới phản hồi đầu tiên | Từ lúc gửi câu hỏi tới sự kiện `progress` đầu tiên | Cảm nhận "hệ thống đã nhận" |
| Thời gian tới nội dung đầu tiên (TTFT) | Tới `answer.delta` đầu tiên (nội dung đã kiểm chứng) | Bao gồm thời gian sinh và kiểm chứng; với H1 (MVP) gần bằng thời gian hoàn tất |
| Thời gian hoàn tất | Tới `run.completed`; báo P50, P95 | Tách theo đường xử lý: lookup, direct, planner |
| Tốc độ sinh | Token/giây của generator | Theo model profile và số yêu cầu đồng thời |
| Thời gian chờ hàng đợi | Thời gian run chờ trước khi được xử lý | Dấu hiệu quá tải |
| Độ trễ từng kênh retrieval | Exact, vector, full-text, traversal, rerank | |
| Số lần gọi LLM mỗi lượt | Theo đường xử lý | Chỉ số chi phí chính |
| Tài nguyên | VRAM, RAM, CPU, GPU utilization | |
| Thời gian build và chuyển release | Build toàn bộ; kích hoạt; rollback | Phục vụ vận hành |

## 2. Phân rã độ trễ theo giai đoạn

```mermaid
flowchart LR
    subgraph D["Đường trực tiếp"]
        D1["Hiểu câu hỏi<br/>định tuyến<br/>(LLM nhỏ)"] --> D2["Retrieval<br/>chọn phiên bản"] --> D3["Sinh câu trả lời<br/>(LLM, chưa hiển thị)"] --> D4["Kiểm chứng"] --> D5["Hiển thị nội dung<br/>đã kiểm chứng"]
    end
    subgraph P["Đường phân rã nhiệm vụ"]
        P1["Hiểu câu hỏi<br/>định tuyến"] --> P2["Tách nhiệm vụ"] --> P3["Specialist<br/>song song"] --> P4["Sinh câu trả lời<br/>+ kiểm chứng"] --> P5["Hiển thị nội dung<br/>đã kiểm chứng"]
    end
```

Trong suốt các giai đoạn, người dùng chỉ nhận sự kiện `progress`. MVP dùng H1 (CONFIRMED, F-04): thời gian tới nội dung đầu tiên gần bằng thời gian hoàn tất. H3 là thực nghiệm; không mặc định H3 nhanh hơn H1 ([AI_PIPELINE.md §7.3](AI_PIPELINE.md#73-phương-án-hiển-thị)).

Mỗi giai đoạn được đo riêng bằng tracing (§6). Nhận định: phần lớn thời gian nằm ở các lần gọi LLM; retrieval và kiểm tra xác định thường nhỏ hơn nhiều, nhưng cần xác nhận bằng số đo.

## 3. Kỹ thuật giảm độ trễ

| Kỹ thuật | Mô tả | Trạng thái |
|---|---|---|
| Đường xử lý trực tiếp | Câu đơn giản không qua planner; tra định danh không cần LLM sinh | CONFIRMED (yêu cầu), PROPOSED (cách làm) |
| Mô hình nhỏ cho router | Router và trích slot dùng mô hình nhỏ | PROPOSED |
| Song song hóa | Specialist độc lập và các kênh retrieval chạy song song | PROPOSED |
| Stream tiến trình | Gửi `progress` sớm để người dùng thấy hệ thống đang xử lý | CONFIRMED (yêu cầu) |
| Stream nội dung đã kiểm chứng | Sau khi toàn bộ câu trả lời đạt kiểm chứng, gửi dần `answer.delta` (H1) | CONFIRMED (F-04) |
| Kiểm nhận định trước, diễn đạt sau | H3; chỉ triển khai sau khi so sánh độ chính xác, độ trễ, chi phí inference với H1 | EXPERIMENTAL |
| Prefix caching | Giữ phần prompt hệ thống cố định ở đầu để engine tái dùng KV cache (vLLM có automatic prefix caching) | EXPERIMENTAL |
| Giữ mô hình trong bộ nhớ | Warm-up khi khởi động; không để mô hình bị giải phóng giữa các yêu cầu | PROPOSED |
| Cache embedding câu hỏi | Cache theo chuỗi câu hỏi đã chuẩn hóa và model embedding | PROPOSED |
| Cache câu trả lời | Không dùng ở phiên bản đầu. Nếu dùng, khóa cache phải gồm `release_id`, `as_of` và dữ kiện người dùng; rủi ro trả sai căn cứ lớn | PROPOSED (không dùng) |

## 4. Đồng thời và hàng đợi

**Phạm vi Ticket 04.** Bộ điều phối của `conversations` giới hạn số tác vụ gọi AI trong một worker API. Mặc định một lượt chạy, bốn lượt chờ, hạn chờ 30 giây theo [API_DESIGN §4.2](API_DESIGN.md#42-vòng-đời-một-lượt-hỏi). Hàng đầy và hết hạn chờ đều ghi kết quả bận. Tách 429 do giới hạn yêu cầu. Đây là tham số demo, chưa phải SLA hay kết quả đo tải GPU.

Các đề xuất cho hạ tầng suy luận và GPU dùng chung vẫn ở mức PROPOSED.

- **Admission control** ở AI Service: giới hạn số run xử lý đồng thời; run vượt giới hạn vào hàng đợi có độ dài tối đa và thời gian chờ tối đa.
- Hàng đợi đầy hoặc chờ quá hạn: trả `UNAVAILABLE` với thông điệp "hệ thống đang bận"; **không chuyển sang cloud** (CONFIRMED).
- Rate limit theo người dùng ở backend để một người không chiếm hết tài nguyên.
- Builder (sinh embedding hàng loạt) chạy ngoài giờ cao điểm hoặc trên tài nguyên riêng để không ảnh hưởng hỏi đáp.
- Ollama mặc định xử lý một yêu cầu song song mỗi mô hình; vLLM dùng continuous batching. Lựa chọn engine ảnh hưởng trực tiếp khả năng chịu tải (xem [MODEL_SERVING.md](MODEL_SERVING.md#3-so-sánh-inference-engine)).

## 5. Kiểm thử tải

| Kịch bản | Mục đích |
|---|---|
| Một người dùng, từng loại câu hỏi | Baseline độ trễ theo đường xử lý |
| Tăng dần người dùng đồng thời | Tìm điểm bão hòa của model server |
| Đột biến (nhiều người hỏi cùng lúc) | Kiểm tra hàng đợi, timeout, thông điệp bận |
| Hỏi đáp trong khi build | Ảnh hưởng của Builder lên hỏi đáp |
| Kích hoạt release khi đang có run | Run đang chạy không bị lỗi hoặc trộn release |

Công cụ ứng viên: k6 hoặc Locust (TBD). Bộ câu hỏi dùng cho kiểm thử tải là câu hỏi tự soạn, không dùng hội thoại thật.

## 6. Đo lường

Giai đoạn luận văn (CONFIRMED 11/12/2026), giám sát tối giản, không thêm container:

- Log JSON có cấu trúc, mọi dòng mang `request_id`.
- **Vết run** trong PostgreSQL, đủ để chạy benchmark sau (CONFIRMED 12/12/2026): độ trễ từng bước (§2), số token, số lần gọi model, model id và phiên bản, `release_id`, cấu hình xử lý (model profile, đường xử lý, cấu hình retrieval), trạng thái câu trả lời và mã lý do, kết quả Decision Policy. Không lưu nội dung câu hỏi trong vết; tuân theo quy định che dữ liệu ở [MEMORY.md](MEMORY.md#7-thông-tin-nhạy-cảm-và-mã-hóa).
- Trang quản trị: health check các dịch vụ; độ trễ p50/p95 tính từ vết run; chỉ số GPU và KV cache đọc từ endpoint `/metrics` của vLLM khi Colab đang bật.
- Cùng dữ liệu vết run dùng cho chương đánh giá hiệu năng.

Giai đoạn triển khai tại trường: OpenTelemetry, Prometheus, Grafana; Langfuse self-host cho trace LLM (EXPERIMENTAL; bản v3 cần thêm ClickHouse, Redis, kho blob).

## 7. Chỉ tiêu giai đoạn luận văn và TBD

Đã chốt (CONFIRMED 11/12/2026):

- Phần cứng: LLM trên Colab Pro qua tunnel, phần còn lại trên laptop 16 GB RAM ([DEPLOYMENT §1.1](DEPLOYMENT.md#11-giai-đoạn-luận-văn-confirmed-11122026)).
- Tải: 1–5 người dùng đồng thời (demo và dùng thử).
- Mốc sơ bộ, không phải chỉ tiêu đã chốt: phản hồi đầu tiên (sự kiện `progress`) khoảng 5 giây, câu trả lời hoàn chỉnh đã kiểm chứng khoảng 30 giây. Với H1, mốc 5 giây áp dụng cho tiến trình. Việc chốt chỉ tiêu chính thức là **DEFERRED** (H-03).

Còn TBD:

- Phần cứng và tải cho giai đoạn triển khai tại trường.
- Chi phí độ trễ thực tế của kiểm chứng trước khi hiển thị, so sánh H1 với H3.
