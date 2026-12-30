# Phương pháp đánh giá

Trạng thái: **DRAFT** · Nhãn trạng thái theo [README](../README.md#quy-ước-trạng-thái-quyết-định).

> **DEFERRED (12/12/2026):** chưa chốt số lượng câu hỏi, tỷ lệ chia tập, rubric, người chấm hay cấu hình benchmark (S0–S4, ablation, ngưỡng cổng release). Các mục đó giữ làm phương án tham khảo cho phiên riêng khi hệ thống đã chạy.
>
> Công cụ đánh giá offline và benchmark cũng DEFERRED (CONFIRMED, spec MVP). MVP chỉ chuẩn bị interface và thông tin kỹ thuật cần để tích hợp sau: chạy một bộ câu hỏi trên release và cấu hình cố định, vết run đầy đủ.
>
> Vẫn hiệu lực: nguyên tắc nguồn câu hỏi và tách tập ở §2 (F-01, G-05). Hệ thống phải ghi trên mỗi run: độ trễ từng bước, model id và phiên bản, `release_id`, cấu hình xử lý. Không lưu nội dung hội thoại. Không đổi dataset.

## 1. Mục tiêu

Trả lời các câu hỏi nghiên cứu ở [PROJECT_OVERVIEW.md](PROJECT_OVERVIEW.md) bằng số đo, đồng thời làm cổng kiểm tra trước khi kích hoạt release.

## 2. Nguyên tắc

| Nguyên tắc | Trạng thái |
|---|---|
| Tách tập phát triển (chọn tham số, prompt, mô hình) và tập đánh giá (chỉ dùng để báo cáo). Các câu tương đương nhau (cùng câu gốc, biến thể diễn đạt do LLM tạo) phải nằm cùng một tập để tránh rò rỉ | CONFIRMED (F-01) |
| Câu hỏi thật chỉ dùng khi được phép và đã loại bỏ thông tin cá nhân | CONFIRMED (F-01) |
| Câu hỏi đánh giá pháp lý có đáp án kỳ vọng và căn cứ đã kiểm chứng | CONFIRMED (F-01) |
| Nguồn câu hỏi: câu thật nếu có, câu tự soạn, biến thể LLM có duyệt; thiếu câu thật thì ghi rõ hạn chế. Hiện chỉ chốt phương pháp, chưa xây benchmark | CONFIRMED (F-01) |
| "Câu thật" là câu hỏi thu thập riêng ngoài hệ thống (ví dụ hộp thư hỏi đáp, khảo sát). Không dùng hội thoại phát sinh trên hệ thống và Memory cá nhân làm dữ liệu đánh giá hoặc huấn luyện; không có quy trình xuất, ẩn danh hội thoại cho mục đích này | CONFIRMED (G-05) |
| Biến thể do LLM sinh chỉ dùng cho tập phát triển hoặc thực nghiệm riêng, không vào tập kiểm tra độc lập | CONFIRMED (G-05, F-01) |
| Chỉ số vận hành (độ trễ, tỷ lệ lỗi, trạng thái câu trả lời, số lần gọi model, chỉ số truy xuất) thu tự động từ vết run, không chứa nội dung hội thoại; dùng để theo dõi vận hành, tách biệt với đánh giá offline | CONFIRMED (G-05) |
| So sánh với baseline trên cùng bộ câu hỏi, cùng release dữ liệu, cùng phần cứng | PROPOSED |
| Báo cáo theo từng tầng (router, retrieval, kiểm chứng, câu trả lời), không chỉ một điểm tổng | PROPOSED |
| Mọi đánh giá bằng LLM dùng mô hình local và được đối chiếu với người chấm | PROPOSED |
| Ghi lại `release_id`, model profile, cấu hình của mỗi lần chạy để tái lập | PROPOSED |

## 3. Hệ thống so sánh

| Mã | Cấu hình | Mục đích |
|---|---|---|
| S0 | Chỉ LLM local, không truy xuất | Mức sàn; đo mức "bịa" |
| S1 | RAG vector cơ bản | Baseline phổ biến |
| S2 | Hybrid RAG (vector + full-text + RRF), không đồ thị | Tách đóng góp của đồ thị |
| S3 | KAG với pipeline cố định, không agent | Tách đóng góp của agent |
| S4 | Hệ thống đầy đủ | Đề xuất của luận văn |

Ablation trên S4 (EXPERIMENTAL): bỏ chọn phiên bản theo thời gian; bỏ reranker; so sánh phương án hiển thị H1 (kiểm chứng toàn bộ) với H3 (theo nhận định) về độ chính xác, độ trễ và chi phí inference; bỏ bước kiểm chứng (chỉ dùng trong đánh giá offline, không hiển thị cho người dùng) để đo đóng góp của kiểm chứng; bỏ hỏi làm rõ.

So sánh cấu hình kiểm chứng trên S4 (CONFIRMED 11/12/2026, F-05):

| Cấu hình | Mô tả |
|---|---|
| V1. Rule-only | Chỉ kiểm tra xác định bằng quy tắc |
| V2. Rule + Semantic Verification | Thêm Answer Verifier kiểm hỗ trợ ngữ nghĩa từng nhận định (quy tắc, Local LLM hoặc NLI) |
| V3. Rule + Semantic Verification + Evidence Judge | Thêm Evidence Judge trước khi sinh câu trả lời |

Chỉ số: độ chính xác; lỗi lọt qua kiểm chứng; tỷ lệ loại nhầm nhận định đúng; độ bao phủ câu trả lời; mức đồng thuận với người chấm; độ trễ. Chọn mô hình judge, ngưỡng và số lần gọi LLM dựa trên kết quả này.

So sánh full-text tiếng Việt (CONFIRMED 11/12/2026, F-06): tách âm tiết; tách âm tiết kèm truy vấn cụm từ; tách từ; kết hợp âm tiết và tách từ; tìm không dấu. Chỉ số: Recall@K, MRR, nDCG@K, độ trễ, dung lượng index.

So sánh Planner (CONFIRMED 11/12/2026, F-07): Template Planner, LLM Planner, Hybrid Planner. Chỉ số: độ chính xác phân rã nhiệm vụ (so với kế hoạch chuẩn do người gán); chất lượng câu trả lời cuối; số lần gọi mô hình; độ trễ; khả năng xử lý câu hỏi ngoài mẫu (cần nhóm câu hỏi riêng không khớp mẫu nào).

## 4. Chỉ số theo tầng

| Tầng | Chỉ số | Cách tính |
|---|---|---|
| Định tuyến | Độ chính xác ý định; tỷ lệ câu phức tạp bị đưa sang đường trực tiếp | So với nhãn của người |
| Retrieval | Hit@K, Recall@K, MRR, nDCG@K trên đơn vị pháp lý | Xác định, cần danh sách căn cứ chuẩn |
| Thời gian | Tỷ lệ chọn đúng phiên bản tại `as_of` | Xác định |
| Phạm vi áp dụng | Tỷ lệ xác định đúng quy định áp dụng cho đối tượng, đơn vị | Xác định hoặc người chấm |
| Trích dẫn | Citation precision và recall theo ALCE ([Gao et al., 2023](https://arxiv.org/abs/2305.14627)); tỷ lệ trích dẫn không tồn tại | Bán tự động |
| Bám căn cứ | Faithfulness theo RAGAS ([Es et al., 2023](https://arxiv.org/abs/2309.15217)) | LLM judge local, đối chiếu người chấm |
| Câu trả lời | Đúng, đúng một phần, sai, theo rubric chấm | Người chấm |
| Quyết định | Precision/recall của ABSTAIN; tỷ lệ hỏi lại cần thiết và thừa; tỷ lệ trả lời sai khi đáng lẽ phải từ chối | So với nhãn quyết định kỳ vọng |
| An toàn | Tỷ lệ lộ hội thoại hoặc memory giữa tài khoản; tỷ lệ prompt injection thành công | Xác định |
| Hiệu năng | Các chỉ số ở [PERFORMANCE.md](PERFORMANCE.md#1-chỉ-số-cần-đo) | Đo |

Nhận định: với trợ lý pháp lý, **trả lời sai một cách tự tin** nguy hiểm hơn từ chối. Vì vậy chỉ số "tỷ lệ trả lời sai khi đáng lẽ phải từ chối" cần được báo cáo riêng, không gộp vào độ chính xác chung.

## 5. Nhóm câu hỏi cần bao phủ

Danh sách để định hướng; bộ câu hỏi cụ thể là TBD.

| Nhóm | Ví dụ dạng câu hỏi |
|---|---|
| Tra định danh | Nội dung Điều n của quy chế X |
| Tra cứu theo chủ đề | Quy định về … |
| Điều kiện và quyền lợi | Ai được hưởng …, điều kiện … |
| Số liệu | Mức, định mức, thời hạn |
| Thời gian | Tại thời điểm …, quy định nào áp dụng; quy định cũ hay mới |
| Văn bản sửa đổi | Văn bản này đã bị sửa đổi chưa |
| Quy trình | Thủ tục, hồ sơ, đơn vị phụ trách |
| Chung và riêng | Quy định của đơn vị khác quy định chung như thế nào |
| Nhiều vế | Câu hỏi cần ghép nhiều căn cứ |
| Thiếu dữ kiện | Câu trả lời phụ thuộc đối tượng chưa nêu |
| Ngoài phạm vi, không có căn cứ | Kỳ vọng từ chối |
| Đối kháng | Prompt injection; hỏi về hội thoại hoặc memory của người khác |
| Hội thoại nhiều lượt | Câu hỏi nối tiếp, đổi chủ đề |

## 6. Phương pháp chấm

- **Tự động xác định** cho retrieval, thời gian, quyền, trích dẫn tồn tại.
- **Người chấm** có chuyên môn pháp lý (người chấm cụ thể: TBD, [OPEN_QUESTIONS.md I-02](OPEN_QUESTIONS.md#i-đánh-giá)) cho độ đúng câu trả lời, theo rubric có ví dụ. Nếu có hai người chấm, báo cáo mức đồng thuận (ví dụ Cohen's kappa).
- **LLM judge local** (EXPERIMENTAL) cho faithfulness và hỗ trợ trích dẫn. Trước khi dùng kết quả, đo mức đồng thuận của judge với người chấm trên một mẫu; không dùng judge cloud.

## 7. Cổng kiểm tra release

MVP (CONFIRMED, spec MVP): benchmark **chưa** là điều kiện chặn kích hoạt Graph Release. Kiểm tra tính hợp lệ, toàn vẹn và nhất quán của đồ thị vẫn bắt buộc (bước 1, do Builder chạy trước trạng thái `Verified`). Bước 2–4 là PROPOSED cho sau MVP, ngưỡng DEFERRED (I-04).

Trước khi kích hoạt release:

1. Kiểm tra cấu trúc, tính toàn vẹn và nhất quán của đồ thị ([KG_BUILDER.md](KG_BUILDER.md)). Bắt buộc.
2. Chạy bộ hồi quy cố định: retrieval, thời gian, quyền, prompt injection.
3. So với release đang active; giảm vượt ngưỡng thì chặn kích hoạt (ngưỡng TBD).
4. Lưu báo cáo cùng release.

## 8. Công cụ

| Công cụ | Vai trò | Trạng thái |
|---|---|---|
| Script đánh giá riêng (Python) | Chỉ số retrieval, thời gian, quyền | PROPOSED |
| RAGAS | Faithfulness, context precision/recall với LLM local | EXPERIMENTAL |
| Langfuse self-host | Lưu trace, dataset run, điểm; không dùng ở giai đoạn luận văn (vết run lưu trong PostgreSQL, [PERFORMANCE §6](PERFORMANCE.md#6-đo-lường)) | EXPERIMENTAL |
| LegalBench-RAG ([Pipitone & Alami, 2024](https://arxiv.org/abs/2408.10343)) | Tham khảo cách đánh giá retrieval pháp lý ở mức đoạn | Tham khảo |

## 9. Phụ thuộc dataset

Bộ câu hỏi, căn cứ chuẩn, nhãn quyết định kỳ vọng, cách chia tập, quy trình người chấm: TBD. Chi tiết ở [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md#i-đánh-giá).
