# Lộ trình

Trạng thái: **DRAFT** · Nhãn trạng thái theo [README](../README.md#quy-ước-trạng-thái-quyết-định).

Toàn bộ lộ trình là PROPOSED. Hạn chót luận văn: **tháng 3/2027**, ưu tiên hoàn thành sớm nhất có thể (CONFIRMED, A-04). Tính từ 11/12/2026, còn khoảng 12–16 tuần, gồm cả nghỉ Tết Nguyên đán và thời gian viết báo cáo. Mốc chi tiết từng giai đoạn: TBD (phụ thuộc tiến độ dataset).

## 1. Thứ tự phân tích chi tiết

Mỗi bước là một chủ đề được phân tích bằng phiên grill-me theo [README.md — Phương pháp phát triển](../README.md#phương-pháp-phát-triển), đầu vào là nhóm câu hỏi tương ứng trong [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md). Thứ tự dựa trên mức ảnh hưởng: quyết định phía trên ràng buộc quyết định phía dưới. Thứ tự này là đề xuất; tác giả có thể đổi thứ tự. Khi một quyết định ảnh hưởng tới chủ đề đã phân tích trước đó, cập nhật lại chủ đề đó.

| Bước | Chủ đề | Lý do đứng ở vị trí này | Đầu ra |
|---|---|---|---|
| 1 | Bối cảnh, phạm vi, chức năng và phân quyền (nhóm A, C) | Chốt bối cảnh dự án, quy trình phê duyệt, MoSCoW; các nhóm sau phụ thuộc phạm vi | Cập nhật SCOPE, REQUIREMENTS, FUNCTIONAL_DESIGN |
| 2 | Dữ liệu và tiếp nhận (nhóm B) | Mọi thiết kế KG, Builder phụ thuộc đây; tác giả quyết định phía dataset. **Quyết định 11/12/2026 (CONFIRMED):** chưa chốt hợp đồng tiếp nhận; dựng schema trên tập thử văn bản thật (B-12); B-01 đến B-11 xử lý khi dataset chuẩn hóa | Hợp đồng tiếp nhận mức khái niệm ([KG_BUILDER §3](KG_BUILDER.md#3-hợp-đồng-tiếp-nhận-dữ-liệu-mức-khái-niệm)); B-08 đã chốt nguồn chuẩn cơ cấu tổ chức |
| 3 | Mô hình pháp lý của Knowledge Graph (nhóm E) | Phiên bản, tác động, phạm vi áp dụng | Schema KG v1, ADR |
| 4 | Hạ tầng (nhóm H) | Quyết định engine, mô hình, chiến lược release | ADR model serving, release |
| 5 | Công nghệ (nhóm D) | Đã chốt: Python/FastAPI, hai tiến trình, Neo4j Community với R1', React + Capacitor (11/12/2026) | [ADR-0003](adr/0003-backend-python-fastapi.md), [ADR-0004](adr/0004-hai-tien-trinh-ung-dung.md), [ADR-0005](adr/0005-release-hai-instance-neo4j.md) |
| 6 | AI pipeline (nhóm F) | Ý định, Specialist, Decision Policy, phương án hiển thị sau kiểm chứng | Cập nhật AI_PIPELINE |
| 7 | Bộ nhớ và dữ liệu cá nhân (nhóm G) | ~~Cơ chế LTM và BVDLCN~~ — đã chốt hướng tự động hóa (12/12/2026) | [MEMORY](MEMORY.md), [SECURITY §8](SECURITY.md#8-dữ-liệu-cá-nhân) |
| 8 | Đánh giá (nhóm I) | **DEFERRED (12/12/2026):** thiết kế tập đánh giá, benchmark, ablation và tối ưu hiệu năng để phiên riêng khi hệ thống đã chạy. Giữ nguyên tắc F-01, G-05 và việc ghi vết run | [EVALUATION](EVALUATION.md) |
| 9 | Triển khai (nhóm J) | Đã chốt phân phối mobile, sao lưu và CI (12/12/2026). J-01 để giai đoạn bàn giao | [DEPLOYMENT](DEPLOYMENT.md) |

## 2. Các giai đoạn

```mermaid
flowchart LR
    P0["P0<br/>Đặc tả và chốt<br/>quyết định"] --> P1["P1<br/>Khung chạy<br/>đầu-cuối"]
    P0 --> DS{{"Dataset sẵn sàng<br/>(bên ngoài)"}}
    P1 --> P2["P2<br/>KG tối thiểu và<br/>hỏi đáp trực tiếp"]
    DS -->|Tích hợp dữ liệu thật| P2
    P2 --> P3["P3<br/>Hiệu lực, áp dụng,<br/>kiểm chứng, hỏi lại"]
    P3 --> P4["P4<br/>Hội thoại nhiều lượt,<br/>memory, quy trình"]
    P1 --> P5["P5<br/>Web và Mobile"]
    P4 --> P6["P6<br/>Đánh giá, bảo mật,<br/>hiệu năng"]
    P5 --> P6
    P6 -.-> P7["P7 (sau MVP)<br/>Giải pháp nâng cao"]
```

MVP = P1–P6, gồm các chức năng Must-have **ở mức tối thiểu** theo [FUNCTIONAL_DESIGN.md §4.1](FUNCTIONAL_DESIGN.md#41-chức-năng-cốt-lõi-mức-tối-thiểu-và-nâng-cao). Giải pháp nâng cao nằm ở P7 và chỉ làm khi còn thời gian.

| Giai đoạn | Nội dung | Tiêu chí hoàn thành |
|---|---|---|
| P0 | Bộ tài liệu này; trả lời OPEN_QUESTIONS; ghi ADR cho quyết định đã xác nhận | Các câu hỏi ảnh hưởng cao đã có câu trả lời |
| P1 | Docker Compose; tiến trình API gồm module backend xác thực và module AI tối giản; SSE đầu-cuối với sự kiện tiến trình; model server local với mô hình nhỏ; model provider abstraction | Một câu hỏi đi từ client tới LLM local, client thấy tiến trình và nhận câu trả lời |
| P2 | Adapter tiếp nhận theo hợp đồng; Document, LegalUnit, Version; release R1'; Exact và Vector retrieval; đường trực tiếp; trích dẫn do hệ thống gắn | Trả lời có trích dẫn đúng trên một tập văn bản nhỏ |
| P3 | Full-text, RRF; traversal một bước theo allowlist; chọn phiên bản theo `as_of`; hiệu lực toàn bộ và từng phần; điều khoản chuyển tiếp (mức tối thiểu); đối tượng, đơn vị, điều kiện áp dụng (mức tối thiểu); Decision Policy; hỏi làm rõ; hướng dẫn liên hệ; kiểm chứng trước khi hiển thị (H1) | Xử lý đúng câu hỏi thời gian và thiếu dữ kiện; không hiển thị nội dung chưa kiểm chứng |
| P4 | Câu hỏi nối tiếp; Short-term Memory, tóm tắt hội thoại; Long-term Memory tự động theo danh sách loại được phép; tách câu nhiều vế theo mẫu ý định; hướng dẫn quy trình từ điều khoản; xuất/xóa hội thoại trong Cài đặt tài khoản | Xử lý câu hỏi nhiều lượt, nhiều vế; người dùng xem/xóa được memory |
| P5 | Hỏi đáp và tra cứu trên Web và Mobile; đồng bộ tài khoản, lịch sử, memory; khu vực pháp chế và quản trị trên Web | Các luồng J1–J7 ở FUNCTIONAL_DESIGN chạy được |
| P6 | Ghi vết run đủ để chạy benchmark sau (độ trễ, phiên bản model, Graph Release, cấu hình xử lý); interface để tích hợp công cụ đánh giá offline sau; kiểm thử bảo mật; kiểm thử tải. Công cụ đánh giá offline, thiết kế tập đánh giá, benchmark và ablation: DEFERRED | Hệ thống ghi đủ dữ liệu vận hành; chưa cần số liệu đánh giá mô hình |
| P7 | Planner LLM và Specialist đầy đủ; reranker; hiển thị theo nhận định (H3, chỉ khi so sánh với H1 cho thấy lợi ích); điều kiện áp dụng có cấu trúc; mô hình hóa quy trình đầy đủ; Evidence Judge | Chỉ giữ giải pháp có số đo cho thấy lợi ích |

Ghi chú:

- Mốc kiểm tra khoảng 15/01/2027: chưa xong P1–P2 trên dữ liệu thật thì hạ cấp Must theo [FUNCTIONAL_DESIGN §4.3](FUNCTIONAL_DESIGN.md#43-điều-kiện-giữ-phạm-vi-must-have) (CONFIRMED).
- Triển khai cho trường nằm ngoài P0–P7, chỉ thực hiện sau khi hệ thống chạy ổn định (CONFIRMED, [SCOPE §5](SCOPE.md#5-giai-đoạn-dự-án-và-triển-khai)).
- P1 không phụ thuộc dataset nên có thể làm trước.
- Cơ chế Long-term Memory đã chốt (G-03, G-07): tự động theo danh sách loại được phép.
- Có thể phát triển và kiểm thử đầu-cuối P2–P6 bằng fixture giả lập trong môi trường test cô lập theo [SCOPE](SCOPE.md#dataset-là-phụ-thuộc-bên-ngoài). Không đưa fixture vào dataset chính thức hoặc release phục vụ người dùng. Adapter tiếp nhận thật, upload, xác minh schema và nghiệm thu trên tập thử thật vẫn phụ thuộc nhóm B. Giữ B-12 và mốc C-08.
- Reranker, LLM judge và các điểm EXPERIMENTAL khác chỉ đưa vào khi có số đo cho thấy lợi ích.

## 3. Rủi ro tiến độ

| Rủi ro | Ảnh hưởng | Giảm thiểu |
|---|---|---|
| Dataset chậm | Chặn tích hợp và nghiệm thu trên dữ liệu thật | Kiểm thử đầu-cuối bằng fixture cô lập, sau đó kiểm lại trên tập thử thật được phép (B-12, K-18) |
| Chưa có phần cứng GPU | Không đo được hiệu năng local thật | Dùng adapter giả, mô hình local nhỏ hoặc API model với bộ thử riêng được phép gửi ra ngoài |
| Phạm vi quá rộng so với thời gian luận văn (hạn tháng 3/2027) | Không hoàn thành phần đánh giá | Must chỉ ở mức tối thiểu ([FUNCTIONAL_DESIGN.md §4](FUNCTIONAL_DESIGN.md#4-phân-loại-chức-năng-moscow)); giải pháp nâng cao dời sang P7 |
