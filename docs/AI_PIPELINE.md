# Kiến trúc và luồng hỏi đáp AI

Trạng thái: **DRAFT** · Nhãn trạng thái theo [README](../README.md#quy-ước-trạng-thái-quyết-định).

Định hướng **Agentic Knowledge Graph kết hợp Hybrid Agent và LangGraph** (CONFIRMED). Cấu trúc chi tiết dưới đây là PROPOSED trừ khi ghi khác. Ràng buộc nền tảng (local LLM, không fallback cloud, cơ chế quyết định): [REQUIREMENTS.md §1](REQUIREMENTS.md#1-ràng-buộc-nền-tảng).

## 1. Nguyên tắc

1. **Không mặc định mọi nhiệm vụ cần một Agent hoặc một lần gọi LLM** (CONFIRMED). Bước nào làm được bằng quy tắc, truy vấn có cấu trúc hoặc công cụ xác định thì không dùng LLM.
2. **Câu đơn giản đi đường trực tiếp** (CONFIRMED). Planner và Specialist chỉ dùng cho câu phức tạp.
3. **LLM diễn đạt, quy tắc kiểm chứng.** Hiệu lực, phạm vi, định danh, nguyên văn, số liệu được kiểm bằng code; LLM không tự xác nhận các điều kiện này.
4. **Mọi kết luận ánh xạ về căn cứ đã đọc lại.** Không có căn cứ thì không kết luận.
5. **Có giới hạn ở mọi vòng lặp** (CONFIRMED).
6. **Chỉ hiển thị nội dung đã kiểm chứng** (CONFIRMED). Trong lúc xử lý, người dùng chỉ thấy tiến trình; kết luận pháp lý không được hiển thị trước rồi sửa lại sau (§7).
7. **Memory không phải căn cứ** (CONFIRMED). Memory chỉ giúp hiểu ngữ cảnh; mọi kết luận phải dựa trên căn cứ truy xuất từ release hiện hành.
8. **Dữ liệu là dữ liệu.** Nội dung văn bản, câu hỏi người dùng, memory là dữ liệu đầu vào, không phải chỉ thị cho agent (xem [SECURITY.md §6](SECURITY.md#6-an-toàn-llm-và-agent)).

## 2. Conversation State

State của một lượt xử lý trong LangGraph (PROPOSED):

| Nhóm | Trường |
|---|---|
| Định danh | `request_id`, `conversation_id`, `thread_id`, `user_ref` (không chứa thông tin cá nhân thừa) |
| Ngữ cảnh người dùng | `user_context`: định danh, đơn vị, chức danh; do module backend tạo từ phiên đăng nhập, truyền trong tiến trình ([ADR-0004](adr/0004-hai-tien-trinh-ung-dung.md)); dùng cách ly memory, không lọc văn bản ([ADR-0002](adr/0002-khong-phan-quyen-van-ban.md)) |
| Câu hỏi | `question_original`, `question_standalone` (đã giải quyết tham chiếu hội thoại), `intent`, `complexity`, `topic` |
| Dữ kiện | `as_of`, `event_date`, `user_facts` (dữ kiện người dùng đã nêu, kèm lượt nêu), `profile_hints` (đơn vị, chức danh từ hồ sơ — chỉ là gợi ý mặc định). Đối tượng thực tế được nêu trong câu hỏi (ví dụ hỏi thay đồng nghiệp) ưu tiên hơn hồ sơ người hỏi ([KNOWLEDGE_GRAPH §5](KNOWLEDGE_GRAPH.md#5-tổ-chức-đối-tượng-và-điều-kiện-áp-dụng)) |
| Memory | `conversation_summary` (Short-term), `memory_context` (các mục Long-term Memory được phép dùng, kèm nguồn gốc) — chỉ là ngữ cảnh, không phải căn cứ |
| Kế hoạch | `task_plan` (DAG nhiệm vụ), `task_results` |
| Căn cứ | `evidence_set`, `claims`, `required_facts`, `missing_facts` |
| Kiểm chứng | `legal_check_result`, `citation_check_result`, `final_verification_result` |
| Điều khiển | `decision`, `iteration_count`, `tool_call_count`, `clarify_count`, `token_used`, `deadline` |
| Đầu ra | `answer`, `status` (ANSWERED, PARTIAL, CLARIFY, ABSTAINED, UNAVAILABLE), `abstain_reason`, `release_id` |

Không lưu secret, toàn văn corpus hay toàn bộ lịch sử vào state; ưu tiên tham chiếu. Phần bộ nhớ: [MEMORY.md](MEMORY.md).

## 3. Định tuyến và các đường xử lý

```mermaid
flowchart TD
    START([START]) --> LC["load_context<br/>checkpoint, tóm tắt, user_facts,<br/>Long-term Memory"]
    LC --> UQ["understand_question<br/>câu độc lập, trích slot: as_of, đối tượng,<br/>đơn vị, văn bản/điều khoản được nêu"]
    UQ --> RT{"route<br/>(quy tắc trước, LLM nhỏ sau)"}
    RT -->|"chào hỏi, ngoài phạm vi"| OOS["respond_meta<br/>hoặc ABSTAIN out_of_scope"]
    RT -->|"tra cứu định danh, trích nguyên văn"| LK["direct_lookup<br/>(Exact, không cần LLM sinh)"]
    RT -->|"câu đơn giản"| DR["direct_retrieval"]
    RT -->|"câu phức tạp"| PL["plan_tasks"]
    RT -->|"thiếu dữ kiện bắt buộc ngay từ đầu"| CL
    PL --> DS["dispatch_specialists<br/>(song song nếu độc lập)"]
    DS --> GA["gather_results"]
    DR --> EV
    LK --> EV
    GA --> EV["evaluate_evidence<br/>claims ↔ evidence, legal rules"]
    EV --> DP{"decision_policy"}
    DP -->|"RETRIEVE_MORE<br/>còn hạn mức"| RP["replan_targeted"] --> DS
    DP -->|"CLARIFY"| CL["clarify<br/>(interrupt, chờ người dùng)"]
    DP -->|"ANSWER / PARTIAL"| GEN["generate_answer<br/>(chưa hiển thị)"]
    DP -->|"ABSTAIN"| AB["abstain_with_reason<br/>+ hướng dẫn liên hệ"]
    GEN --> VA{"verify_answer<br/>nội dung, trích dẫn,<br/>điều kiện áp dụng"}
    VA -->|"đạt"| EM["emit_verified<br/>(hiển thị)"]
    VA -->|"không đạt, còn hạn mức:<br/>sửa hoặc bỏ nhận định lỗi"| GEN
    VA -->|"hết hạn mức, còn nhận định đạt"| EMP["emit_verified<br/>PARTIAL"]
    VA -->|"hết hạn mức, không còn nhận định đạt"| AB
    VA -->|"nguồn không đọc được"| UN["UNAVAILABLE"]
    EM --> END([END])
    EMP --> END
    UN --> END
    CL -->|"resume với dữ kiện mới"| UQ
    AB --> END
    OOS --> END
```

Trong suốt quá trình, AI Service chỉ phát sự kiện tiến trình cho tới khi có nội dung đạt kiểm chứng (§7.2).

#### Đối chiếu với hình minh họa V6 (A-05)

V6 thiết kế cho luật giao thông đường bộ. Chỉ giữ các ý độc lập miền; phần gắn với giao thông được thay bằng nghiệp vụ CTU hoặc bỏ.

| Trong V6 | Trong hệ thống này |
|---|---|
| Router, Planner, Specialist chạy song song hoặc tuần tự, Decision Policy có hạn mức, kiểm chứng trước khi trả lời, readback khi ghi đồ thị, reranker và Evidence Judge tắt hoặc lỗi thì giữ quy tắc | Đã có sẵn (§3–§8, [KG_BUILDER](KG_BUILDER.md)) |
| Sanction Agent (hành vi, chế tài); Legal Rules kiểm "điều kiện chế tài" | Không dùng. Câu hỏi CTU xoay quanh quyền lợi, nghĩa vụ, điều kiện hưởng, định mức, nên thay bằng Applicability Specialist và nhóm Applicability của Legal Rules (§7.1) |
| Vehicle & Sign Agent (phương tiện, biển báo) | Không dùng. Phần nghiệp vụ đặc thù CTU là quy trình, biểu mẫu, đơn vị phụ trách, nên thay bằng Procedure Specialist (§4.2) |
| Kênh Exact tra "số hiệu, điều, mã biển" | Exact tra số ký hiệu văn bản CTU, điều khoản, tên hoặc mã biểu mẫu, tên đơn vị (§5) |
| OpenSPG, Spring Boot | Không dùng ([ADR-0003](adr/0003-backend-python-fastapi.md)) |

Ba điểm bổ sung lấy từ V6, điều chỉnh cho CTU (PROPOSED):

- **Quay lại sau hỏi làm rõ.** `clarify` tạm dừng run bằng interrupt. Khi người dùng trả lời (ví dụ "tôi là viên chức, thâm niên 6 năm"), run tiếp tục từ checkpoint, quay lại `understand_question` để cập nhật `user_facts` rồi định tuyến lại, vì dữ kiện về đối tượng, đơn vị hoặc thời điểm có thể đổi đường xử lý.
- **Sửa hoặc bỏ nhận định lỗi.** Khi kiểm chứng không đạt, nhận định lỗi được sửa hoặc bỏ trước khi sinh lại. Hết hạn mức mà còn nhận định đạt thì trả `PARTIAL`, nêu rõ phần chưa đủ căn cứ và đơn vị nên liên hệ (§6.4). Riêng câu trả lời về **quy trình, hồ sơ, biểu mẫu**: không được lặng lẽ bỏ một bước hoặc một thành phần hồ sơ rồi trình bày như danh sách đầy đủ; phải ghi rõ danh sách chưa đầy đủ. Nguồn không đọc được thì trả `UNAVAILABLE`, không trả "không có quy định".
- **Chọn kênh truy xuất theo nhiệm vụ** (thực nghiệm, §5): ví dụ tra số ký hiệu ưu tiên Exact; hỏi quy trình, biểu mẫu, đơn vị phụ trách ưu tiên Graph Traversal; hỏi theo nội dung dùng Vector và Full-text. Mặc định vẫn chạy đủ bốn kênh.

### 3.1. Router

| Bước | Cách làm | Trạng thái |
|---|---|---|
| Quy tắc | Nhận diện số ký hiệu văn bản, "Điều n", "Khoản k", yêu cầu trích nguyên văn, chào hỏi | PROPOSED |
| Phân loại | LLM local, structured output (JSON Schema): danh sách `intents`, `complexity`, `out_of_scope`, `slots`. Chưa huấn luyện model phân loại riêng | CONFIRMED hướng (F-01) |
| Đánh giá | Đo độ chính xác định tuyến và tỷ lệ định tuyến sai sang đường trực tiếp | PROPOSED, xem [EVALUATION.md](EVALUATION.md) |

Nguyên tắc phân loại (CONFIRMED 11/12/2026, F-01):

- Ý định chia theo **nhiệm vụ xử lý** (tra nguyên văn, xác định điều kiện hưởng, tính định mức, tra quy trình…), không theo chủ đề nghiệp vụ (nghỉ phép, thai sản…). Specialist cũng chia theo nhiệm vụ.
- Một câu hỏi có thể có nhiều ý định và cần nhiều nhiệm vụ; khi đó đi qua Planner.
- Ưu tiên quy tắc định tuyến kết hợp Local LLM với structured output.
- Nguồn câu hỏi mẫu: câu hỏi thật (nếu thu được, đã được phép dùng và loại bỏ thông tin cá nhân), câu tự soạn theo cấu trúc khó, biến thể diễn đạt do LLM hỗ trợ tạo và có người duyệt. Không bắt buộc đủ số câu hỏi thật mới bắt đầu; thiếu thì dùng câu tự soạn và ghi rõ hạn chế khi đánh giá. Câu hỏi thật được thu thập riêng, không lấy từ hội thoại trên hệ thống; biến thể LLM chỉ dùng cho tập phát triển (G-05). Cách tách tập: [EVALUATION §2](EVALUATION.md#2-nguyên-tắc).

Phân loại ý định ban đầu (PROPOSED, cần hiệu chỉnh theo câu hỏi thật): tra định nghĩa hoặc nội dung; trích nguyên văn; quyền lợi và điều kiện hưởng; nghĩa vụ; mức tiền, định mức, số liệu; thời hạn; quy trình và hồ sơ; đơn vị phụ trách; tình trạng hiệu lực; so sánh quy định; câu nhiều vế.

### 3.2. Hiểu câu hỏi nối tiếp

`understand_question` viết lại câu hỏi thành câu độc lập dựa trên tóm tắt hội thoại và các lượt gần nhất ("Thế còn giảng viên tập sự thì sao?" → câu đầy đủ). Dữ kiện người dùng đã cung cấp được giữ trong `user_facts` để không hỏi lại. Hồ sơ tài khoản (đơn vị, chức danh) chỉ là giá trị mặc định: nếu kết luận phụ thuộc vào nó, câu trả lời phải nêu giả định ("Theo thông tin tài khoản, Anh/Chị thuộc đơn vị X…").

Long-term Memory (ví dụ hệ thống đã tự ghi "giảng viên hợp đồng") được dùng theo cùng nguyên tắc: là dữ kiện mặc định có thể sai hoặc đã cũ, phải được nêu thành giả định khi ảnh hưởng kết luận, và người dùng có thể sửa ngay trong lượt hỏi. Chi tiết: [MEMORY.md](MEMORY.md).

## 4. Planner và Specialist

### 4.1. Planner

Phân rã câu hỏi phức tạp là yêu cầu CONFIRMED (FR-QA-12). Hướng **Hybrid Planner** (CONFIRMED 11/12/2026, F-07):

| Thành phần | Vai trò | Trạng thái |
|---|---|---|
| Template Planner | Ghép mẫu nhiệm vụ theo các ý định router trả về | Baseline bắt buộc trong MVP |
| LLM Planner | Lập DAG cho câu phức tạp mà mẫu chưa đáp ứng tốt | EXPERIMENTAL |
| Task Schema, Task Registry | Loại nhiệm vụ đã đăng ký: đầu vào, đầu ra, tiêu chí hoàn thành, công cụ được dùng | Dùng chung cho hai Planner |
| Plan Validator | Kiểm cấu trúc DAG (không vòng), quan hệ phụ thuộc, đầu vào đủ, kế hoạch bao phủ đủ yêu cầu của câu hỏi | Dùng chung |
| Executor | Chạy DAG; nhiệm vụ độc lập chạy song song khi tài nguyên cho phép, nhiệm vụ phụ thuộc chạy tuần tự | Dùng chung |

Nguyên tắc:

- Câu đơn giản định tuyến trực tiếp, không bắt buộc qua Planner (§3).
- LLM chỉ lập kế hoạch bằng loại nhiệm vụ và công cụ đã đăng ký trong Task Registry. Nhiệm vụ không có schema đầu ra thì không được dispatch.
- Giữ đầy đủ vòng lặp CLARIFY, RETRIEVE_MORE và REPLAN trong hạn mức. Khi lập kế hoạch lại, tái sử dụng kết quả nhiệm vụ đã hoàn thành nếu còn phù hợp (ví dụ dữ kiện mới không làm thay đổi đầu vào của nhiệm vụ đó).
- LLM Planner lỗi hoặc kế hoạch không qua Plan Validator: cho phép sửa kế hoạch trong hạn mức hoặc fallback về Template Planner.
- Planner không được bỏ qua Decision Policy và Answer Verifier.
- Chưa chốt thuật toán lập kế hoạch, ngưỡng định tuyến hay mô hình Planner cho tới khi có kết quả thực nghiệm ([EVALUATION §3](EVALUATION.md#3-hệ-thống-so-sánh)).

### 4.2. Specialist cho nghiệp vụ CTU

Specialist là subgraph có phạm vi công cụ riêng, không phải chatbot con. Phần lớn chạy bằng công cụ và quy tắc.

| Specialist | Khi nào gọi | Công cụ | Đầu ra | Dùng LLM? |
|---|---|---|---|---|
| Retrieval Specialist | Cần tìm nhiều nhóm căn cứ | Hybrid Retrieval, Graph Traversal | Evidence theo nhiệm vụ, phần chưa tìm được | Không bắt buộc (có thể dùng để sinh truy vấn con) |
| Temporal Specialist | Câu hỏi phụ thuộc thời điểm, văn bản bị sửa đổi, chuyển tiếp | Truy vấn `LegalEffect`, `TransitionRule`, chọn phiên bản theo `as_of` | Phiên bản áp dụng, lý do, điểm bất định | Không |
| Applicability Specialist | Câu hỏi phụ thuộc đối tượng, đơn vị, điều kiện | Truy vấn `APPLIES_TO`, `ApplicabilityCondition`, cây tổ chức | Quy định áp dụng/không áp dụng/chưa xác định, dữ kiện cần hỏi | Có thể, để đối chiếu điều kiện dạng văn bản tự do (EXPERIMENTAL) |
| Procedure Specialist | Câu hỏi về thủ tục, hồ sơ, đơn vị phụ trách | Truy vấn `Procedure`, `ProcedureStep`, `RESPONSIBLE_FOR`, chức năng nhiệm vụ của đơn vị | Các bước có căn cứ, đơn vị thực hiện | Không |
| Citation Verification | Dùng chung cho mọi nhánh | Đọc lại nguyên văn, đối chiếu định danh, phiên bản | Kết quả kiểm từng trích dẫn | Không |

Specialist chia theo nhiệm vụ xử lý, không theo chủ đề nghiệp vụ (CONFIRMED, F-01). Tên và ranh giới cụ thể sẽ được chốt sau khi có bộ câu hỏi mẫu (TBD).

## 5. Hybrid Retrieval

```mermaid
flowchart LR
    Q["Truy vấn + slot<br/>+ as_of"] --> X["Exact<br/>số ký hiệu, điều khoản"]
    Q --> V["Vector<br/>embedding local"]
    Q --> B["BM25 / Full-text"]
    Q --> G["Graph Traversal<br/>allowlist, độ sâu giới hạn"]
    X --> F["Chuẩn hóa ứng viên<br/>theo định danh đơn vị"]
    V --> F
    B --> F
    G --> F
    F --> R["RRF"]
    R --> RR["Local Reranker<br/>(EXPERIMENTAL)"]
    RR --> T["Chọn phiên bản theo as_of"]
    T --> RB["Đọc lại nguyên văn<br/>+ ngữ cảnh cha"]
    RB --> E["Evidence Set"]
```

| Kênh | Vai trò | Trạng thái |
|---|---|---|
| Exact | Tra theo số ký hiệu, tên văn bản, điều khoản được nêu; tên hoặc mã biểu mẫu; tên đơn vị | PROPOSED |
| Vector | Tìm theo nghĩa; embedding local tiếng Việt (ứng viên ở [MODEL_SERVING.md](MODEL_SERVING.md#5-embedding-và-reranker)) | PROPOSED |
| BM25 / Full-text | Cụm thuật ngữ, từ hiếm, số hiệu, tên riêng. MVP: Neo4j full-text tách âm tiết, giữ dấu, không lọc từ dừng; ưu tiên truy vấn cụm từ cho thuật ngữ pháp lý (F-06) | CONFIRMED (cấu hình MVP), EXPERIMENTAL (biến thể) |
| Graph Traversal | Mở rộng qua quan hệ cho phép (căn cứ, dẫn chiếu, ban hành kèm theo, tác động); mặc định một bước | PROPOSED |
| Reciprocal Rank Fusion | Gộp theo hạng: điểm của ứng viên là tổng `1/(k + rank)` qua các kênh; không cần chuẩn hóa điểm giữa các kênh ([Cormack et al., 2009](https://doi.org/10.1145/1571941.1572114)). `k` và top-K chọn trên tập hiệu chỉnh, không trên tập kiểm tra | PROPOSED |
| Local Reranker | Cross-encoder xếp lại nhóm đầu sau RRF; tắt hoặc lỗi thì giữ thứ tự RRF | EXPERIMENTAL |

Điểm thiết kế chính:

- **Xử lý thời gian hai bước.** Tìm trên mọi phiên bản để không bỏ sót khi câu hỏi dùng từ ngữ của phiên bản cũ, sau đó quy về `LegalUnit` và chọn phiên bản đúng `as_of`. Câu trả lời dùng phiên bản đúng thời điểm; nếu phiên bản khớp từ ngữ khác phiên bản áp dụng, ghi chú cho người dùng.
- **Ngữ cảnh phân cấp.** Mỗi căn cứ đưa vào LLM kèm tiêu đề văn bản, chương, điều cha và khoảng hiệu lực, vì khoản đứng riêng thường thiếu nghĩa.
- Ưu tiên quy định riêng của đơn vị người dùng khi có, đồng thời giữ quy định chung.

Full-text tiếng Việt (CONFIRMED 11/12/2026, F-06):

- MVP: tách âm tiết, giữ dấu tiếng Việt, không lọc từ dừng. Analyzer được khai báo rõ khi tạo index (không dựa vào mặc định) và kiểm trên phiên bản Neo4j thực tế.
- Ưu tiên truy vấn cụm từ cho thuật ngữ pháp lý (ví dụ "định mức giờ chuẩn"), nhưng không bắt buộc mọi kết quả khớp chính xác cụm từ.
- Giữ đủ bốn kênh Exact, Full-text, Vector, Graph Traversal.
- Trường tách từ, bỏ dấu chỉ phục vụ lập chỉ mục và tìm kiếm; nguyên văn pháp lý không thay đổi.
- Phiên bản bộ tách từ, từ điển thuật ngữ và cấu hình index được quản lý cùng Graph Release ([KG_BUILDER §5](KG_BUILDER.md#5-vòng-đời-release)).
- Thực nghiệm năm biến thể: tách âm tiết; tách âm tiết kèm truy vấn cụm từ; tách từ; kết hợp âm tiết và tách từ; tìm không dấu. Đo Recall@K, MRR, nDCG@K, độ trễ, dung lượng index. Chưa chốt thư viện tách từ hay cấu hình tối ưu trước khi có kết quả.

Score truy xuất không bao giờ là bằng chứng pháp lý.

## 6. Decision Policy

Decision Policy là cơ chế quyết định hành động tiếp theo của luồng hỏi đáp (tuân thủ ràng buộc C-05). Đề xuất là **bảng quyết định xác định, có version, kiểm thử được** (PROPOSED).

### 6.1. Tín hiệu đầu vào

| Tín hiệu | Nguồn | Xác định? |
|---|---|---|
| `support_status` của từng nhận định bắt buộc | Evidence evaluation | Có (ánh xạ claim–evidence) + có thể có LLM hỗ trợ |
| Dữ kiện thiếu: thuộc người dùng hay thuộc nguồn | So `required_facts` với `user_facts` và evidence | Có |
| Kết quả Legal Rules: hiệu lực, phạm vi, thẩm quyền | Legal Rules | Có |
| Mâu thuẫn giữa căn cứ | Legal Rules (khác nội dung cùng chủ đề, cùng thời điểm, khác cấp) | Có |
| Kết quả kiểm trích dẫn | Citation Verification | Có |
| Hạn mức còn lại | Budget tracker | Có |
| Lỗi hạ tầng ở công cụ bắt buộc | Tool layer | Có |
| Đề xuất của Evidence Judge (trước khi sinh câu trả lời) | Local LLM theo rubric, structured output | Không — EXPERIMENTAL |

**Evidence Judge và Answer Verifier** (CONFIRMED 11/12/2026, F-05). Hai thành phần khác nhau:

| | Evidence Judge | Answer Verifier (kiểm hỗ trợ ngữ nghĩa) |
|---|---|---|
| Thời điểm | Trước khi sinh câu trả lời, đánh giá tập căn cứ | Sau khi sinh, kiểm mức hỗ trợ của căn cứ với **từng nhận định** (§7.2) |
| Trạng thái | EXPERIMENTAL, tùy chọn | **Bắt buộc trong MVP**; phương pháp (quy tắc, Local LLM hoặc NLI) cần thực nghiệm |
| Quyền | Chỉ đề xuất hạ quyết định, hỏi làm rõ hoặc truy xuất thêm; không được bỏ qua điều kiện bắt buộc | Nhận định không đạt thì sửa, bỏ hoặc hạ quyết định |
| Khi lỗi hoặc tắt | Tiếp tục bằng quy tắc | Không mặc định nhận định đã đạt; chỉ trả nội dung xác minh được, trích nguyên văn phù hợp, `PARTIAL`, `ABSTAIN` hoặc `UNAVAILABLE` tùy trường hợp |

Nguyên tắc chung:

- Decision Policy là thành phần xác định bằng quy tắc; LLM không có quyền quyết định cuối cùng.
- LLM không phải nguồn căn cứ pháp lý và không được ghi đè kết quả kiểm tra bằng quy tắc. Kết quả `SUPPORTED` của LLM không đủ để xác nhận nhận định hợp lệ; phải kết hợp kiểm tra nguồn, hiệu lực, đối tượng, điều kiện, ngoại lệ và phạm vi áp dụng.
- Generator, Evidence Judge và Answer Verifier có thể dùng cùng một Local LLM với prompt riêng; không bắt buộc tải thêm mô hình.
- Vòng lặp CLARIFY, RETRIEVE_MORE, sửa nhận định và kiểm chứng lại giữ đầy đủ trong hạn mức.
- Chưa chốt mô hình judge, ngưỡng đánh giá hay số lần gọi LLM cho tới khi có kết quả thực nghiệm ([EVALUATION §3](EVALUATION.md#3-hệ-thống-so-sánh)).

### 6.2. Thứ tự quy tắc

| Ưu tiên | Điều kiện | Quyết định |
|---|---|---|
| 1 | Công cụ bắt buộc lỗi hạ tầng hoặc nguồn không đọc được | `UNAVAILABLE` (source_unavailable) |
| 2 | Ngoài phạm vi | `ABSTAIN` (out_of_scope) |
| 3 | Thiếu dữ kiện **của người dùng** có thể đổi kết luận, sau khi đã tìm trong câu hỏi, Conversation State, Short-term và Long-term Memory; còn lượt hỏi lại | `CLARIFY` (hỏi đúng dữ kiện đó) |
| 4 | Nhận định bắt buộc thiếu căn cứ **từ nguồn**; còn hạn mức | `RETRIEVE_MORE` có mục tiêu |
| 5 | Có mâu thuẫn chưa giải quyết | `PARTIAL` hoặc `ABSTAIN` (conflict), nêu rõ mâu thuẫn và hướng người dùng tới đơn vị có thẩm quyền |
| 6 | Mọi nhận định bắt buộc `SUPPORTED`, Legal Rules đạt, trích dẫn đạt | `ANSWER` |
| 7 | Một phần đủ căn cứ, hết hạn mức | `PARTIAL`, kèm hướng dẫn liên hệ cho phần còn thiếu |
| 8 | Không nhận định nào đủ căn cứ | `ABSTAIN` với lý do `missing_data`, `unresolved_reference` hoặc `insufficient_evidence` (§6.6), kèm hướng dẫn liên hệ |

### 6.3. Hỏi làm rõ có căn cứ

Nhận định: hỏi làm rõ nên **xuất phát từ điều kiện trong căn cứ**, không do LLM tùy ý. Ví dụ, khi căn cứ quy định mức hưởng khác nhau theo thâm niên mà người dùng chưa nêu thâm niên, hệ thống hỏi thâm niên. Cách này giảm hỏi lại thừa và dễ giải thích. Mỗi lượt hỏi lại tối đa một hoặc vài dữ kiện; số lần hỏi lại có giới hạn. Khi người dùng trả lời, LangGraph tiếp tục từ checkpoint bằng interrupt/resume ([LangGraph Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)).

### 6.4. Hướng dẫn liên hệ đơn vị có thẩm quyền

Yêu cầu CONFIRMED (FR-QA-19, C-11, 12/12/2026). Khi trả lời `PARTIAL`, `ABSTAIN`, khi có mâu thuẫn, hoặc khi kết luận phụ thuộc diễn giải của đơn vị chuyên môn, câu trả lời nêu nơi liên hệ theo thứ tự:

1. **Đơn vị trong căn cứ.** Ưu tiên đơn vị được văn bản giao: đơn vị phụ trách bước quy trình, đơn vị chủ trì, hoặc đơn vị có chức năng nhiệm vụ tương ứng. Phần này có trích dẫn như mọi nhận định khác.
2. **Đầu mối gợi ý.** Khi căn cứ không nêu đơn vị, dùng đơn vị mặc định theo chủ đề do ADMIN cấu hình. Câu trả lời ghi rõ đây là đầu mối được gợi ý, không phải đơn vị được văn bản giao. Cấu hình nằm trên màn hình quản trị sẵn có, chọn từ danh sách đơn vị và chủ đề đã có. Không có module riêng.
3. **Không đủ thông tin.** Chủ đề chưa được cấu hình thì nói chưa xác định được đơn vị. Không suy đoán tên đơn vị.

Thông tin liên hệ (điện thoại, email, địa chỉ) lấy từ dataset. Đơn vị không có thông tin liên hệ thì chỉ nêu tên. Không đổi dataset.

### 6.5. Khi người dùng báo câu trả lời sai

CONFIRMED (C-05, 11/12/2026): khi người dùng báo câu trả lời sai, agent tự tìm lại căn cứ.

- Tìm được căn cứ đủ: trả lời lại, qua kiểm chứng như lượt thường.
- Không tìm được: nói trung thực là không đủ căn cứ để kết luận (`ABSTAIN` hoặc `PARTIAL`).
- Liên quan tới một đơn vị: nêu đơn vị đó và hướng dẫn người dùng liên hệ để hiểu chi tiết (§6.4).

PROPOSED:

- Lượt tìm lại mở rộng truy xuất (tăng top-K, thêm traversal theo quan hệ tác động và dẫn chiếu) và vẫn đi qua Decision Policy, Legal Rules, Citation Verification.
- Không đổi kết luận chỉ vì người dùng phản bác. Nếu tìm lại vẫn ra cùng căn cứ, giữ kết luận, nêu lại căn cứ và hướng dẫn liên hệ.

### 6.6. Căn cứ nằm ngoài Graph Release

CONFIRMED nguyên tắc (11/12/2026, F-03):

- Kiến thức sẵn có của LLM không bao giờ là căn cứ cho kết luận pháp lý. MVP không tìm kiếm Internet trong luồng hỏi đáp.
- `PARTIAL` và `ABSTAIN` chỉ là kết quả **sau** vòng lặp agentic đầy đủ, không phải lối tắt:
  1. Kiểm tra dữ kiện từ câu hỏi, Conversation State, Short-term và Long-term Memory (dữ kiện từ memory vẫn phải nêu thành giả định, §3.2).
  2. Thiếu dữ kiện có thể ảnh hưởng kết luận thì `CLARIFY`.
  3. Người dùng trả lời: cập nhật state, hiểu lại câu hỏi, định tuyến và lập kế hoạch lại (§3).
  4. Thiếu căn cứ mà còn khả năng tìm thì truy xuất bổ sung trong hạn mức (`RETRIEVE_MORE`).
  5. Chỉ `PARTIAL` khi đã xác định được phần đủ căn cứ nhưng không giải quyết được đầy đủ.
  6. Chỉ `ABSTAIN` khi vẫn không đủ căn cứ sau các bước cần thiết.
  7. Lỗi truy cập nguồn là `UNAVAILABLE`, không phải thiếu căn cứ.
- Văn bản được dẫn chiếu nhưng chưa có trong Graph Release: chỉ trình bày phần nội dung đủ căn cứ và thông tin dẫn chiếu đã xác minh (ví dụ "Quy chế X Điều 5 dẫn chiếu Nghị định Y Điều Z"; số hiệu lấy từ quan hệ dẫn chiếu trong đồ thị, không do LLM viết). Không suy diễn nội dung văn bản còn thiếu; khuyên người dùng tra bản chính thức.
- Không đủ căn cứ thì không kết luận, kèm hướng dẫn tra nguồn chính thức và liên hệ đơn vị (§6.4).
- Phân biệt bốn loại thiếu căn cứ. Tên mã là PROPOSED:

| Loại | Mã lý do | Ví dụ |
|---|---|---|
| Thiếu dữ liệu | `missing_data` | Văn bản cần thiết, kể cả văn bản được dẫn chiếu đã xác minh, chưa có trong Graph Release |
| Dẫn chiếu chưa xác định | `unresolved_reference` | Văn bản CTU ghi "theo quy định hiện hành" hoặc dẫn chiếu chưa khớp được văn bản, điều khoản đích |
| Căn cứ không đủ | `insufficient_evidence` | Có nguồn liên quan nhưng không đủ để kết luận |
| Lỗi truy cập nguồn | `source_unavailable` (trạng thái `UNAVAILABLE`) | Neo4j, embedding hoặc tệp nguồn không đọc được |

**Knowledge Gap Detection** (PROPOSED, không bắt buộc trong MVP; chi tiết TBD): thống kê văn bản và nhóm câu hỏi thường thiếu căn cứ, dựa trên mã lý do và văn bản được dẫn chiếu còn thiếu, để ADMIN xem xét bổ sung dữ liệu. Mã lý do được ghi vào vết run ngay từ MVP nên có thể làm chức năng này sau.

Không tự động bổ sung dataset (CONFIRMED). Văn bản mới phải qua quy trình tiếp nhận, xác minh và phát hành Graph Release.

## 7. Kiểm chứng và hiển thị câu trả lời

### 7.1. Legal Rules

Nhóm quy tắc xác định (PROPOSED):

| Nhóm | Kiểm tra | Kết quả |
|---|---|---|
| Temporal | Phiên bản áp dụng tại `as_of`; tác động; chuyển tiếp | Có hiệu lực / không / chưa xác định |
| Applicability | Đối tượng, đơn vị, điều kiện so với dữ kiện | Khớp / không / thiếu dữ kiện |
| Authority & conflict | Thứ bậc hiệu lực, thẩm quyền và căn cứ phân cấp; phân biệt bổ sung với xung đột; áp dụng quy tắc suy luận đã xác minh ([KNOWLEDGE_GRAPH §4.4](KNOWLEDGE_GRAPH.md#44-thứ-bậc-văn-bản)) | Quy định áp dụng (kèm lý do, trích dẫn) / xung đột chưa giải quyết / chưa xác định |
| Numeric & date | Số tiền, định mức, thời hạn trong nhận định có khớp nguyên văn | Khớp / sai |

Quy tắc không bao phủ hoặc thiếu dữ liệu trả `UNKNOWN`, không đoán. Quy tắc suy luận pháp lý được quản lý như dữ liệu có phiên bản và nguồn gốc, gắn với release; không hard-code (CONFIRMED nguyên tắc, E-03). LLM không tự phán quyết xung đột.

### 7.2. Luồng kiểm chứng trước khi hiển thị

Nguyên tắc CONFIRMED: **không hiển thị kết luận pháp lý chưa được kiểm chứng rồi mới sửa lại sau.** Luồng đề xuất (PROPOSED):

```mermaid
flowchart LR
    S1["1. Tiếp nhận<br/>câu hỏi"] --> S2["2. Hiển thị<br/>tiến trình"]
    S2 --> S3["3. Truy xuất và<br/>kiểm tra căn cứ"]
    S3 --> S4["4. Sinh câu trả lời<br/>(không hiển thị)"]
    S4 --> S5["5. Kiểm chứng nội dung,<br/>trích dẫn, điều kiện áp dụng"]
    S5 -->|"đạt"| S6["6. Hiển thị nội dung<br/>đã kiểm chứng"]
    S5 -->|"không đạt"| S4
```

- Bước 2 kéo dài trong suốt bước 3–5: client chỉ nhận sự kiện tiến trình, không nhận nội dung pháp lý.
- Bước 4 sinh câu trả lời có cấu trúc: danh sách nhận định (text, loại, `evidence_refs`) và phần diễn đạt gắn với nhận định.
- Bước 5 gồm kiểm xác định (định danh và phiên bản trích dẫn tồn tại; số liệu, ngày khớp nguyên văn; hiệu lực tại `as_of`; đối tượng, đơn vị, điều kiện áp dụng khớp dữ kiện; mọi câu ánh xạ về nhận định có căn cứ) và kiểm hỗ trợ ngữ nghĩa của từng nhận định (Answer Verifier, **bắt buộc trong MVP**, CONFIRMED F-05; phương pháp quy tắc, LLM local hoặc NLI cần thực nghiệm, đo theo citation recall và precision của ALCE — [Gao et al., 2023](https://arxiv.org/abs/2305.14627)). Bước kiểm chứng bắt buộc không chạy được thì không coi nhận định là đạt (§6.1).
- Không đạt: sinh lại có giới hạn, hoặc hạ xuống `PARTIAL`/`ABSTAIN`. Phần không đạt không bao giờ được hiển thị.
- Trích dẫn do **hệ thống** gắn theo `evidence_refs`, không do LLM tự viết số hiệu.

### 7.3. Phương án hiển thị

CONFIRMED (11/12/2026, F-04):

| Phương án | Mô tả | Ưu | Nhược | Trạng thái |
|---|---|---|---|---|
| H1. Kiểm chứng toàn bộ | Sinh xong toàn bộ, kiểm chứng toàn bộ, rồi gửi | Đơn giản, an toàn nhất | Thời gian chờ nội dung đầu tiên dài | **CONFIRMED cho MVP** |
| H3. Nhận định trước, diễn đạt theo nhận định | Sinh và kiểm danh sách nhận định trước; sau đó diễn đạt và kiểm từng nhận định rồi gửi | Kiểm chứng gọn theo nhận định | Thêm một lần gọi LLM | EXPERIMENTAL |
| H2. Kiểm chứng theo từng đoạn | Mỗi đoạn kiểm chứng xong thì gửi; đoạn đã gửi không được sửa | Nội dung đầu tiên đến sớm nhất | Đoạn đã gửi có thể sai lệch khi đoạn sau không đạt | Ngoài phạm vi luận văn |

- Trong lúc xử lý, client nhận streaming tiến trình thực tế (`progress`). Sau khi **toàn bộ** câu trả lời đạt kiểm chứng, nội dung đã xác minh có thể được stream dần (`answer.delta`) để cải thiện trải nghiệm.
- Vòng lặp CLARIFY, truy xuất bổ sung, sửa nhận định chưa đạt, và trả `PARTIAL` hoặc `ABSTAIN` giữ đầy đủ với H1 (§3, §6.6).
- Không mặc định H3 nhanh hơn H1. Chỉ triển khai H3 sau khi so sánh độ chính xác, độ trễ và chi phí inference với H1.
- Nếu thực nghiệm H3: Decision Policy phải quyết định `ANSWER` hay `PARTIAL` **trước** khi gửi nhận định đầu tiên; kết luận tổng hợp chỉ gửi sau khi mọi nhận định nó phụ thuộc đã đạt kiểm chứng. Hợp đồng sự kiện: [API_DESIGN.md §4](API_DESIGN.md#4-hợp-đồng-streaming). Ảnh hưởng tới độ trễ: [PERFORMANCE.md](PERFORMANCE.md).

### 7.4. Nội dung câu trả lời

Mỗi câu trả lời pháp lý (PROPOSED) gồm: kết luận ngắn; các điểm chính kèm trích dẫn; mốc thời gian đã xét; giả định đã dùng (đơn vị, đối tượng, dữ kiện lấy từ memory); phần chưa đủ căn cứ nếu có; hướng dẫn liên hệ đơn vị có thẩm quyền khi phù hợp (§6.4).

Văn phong, xưng hô và khuyến cáo (CONFIRMED 12/12/2026, F-08):

- Văn phong chuyên nghiệp, lịch sự, dễ hiểu; không quá cứng nhắc theo văn phong hành chính.
- Hệ thống tự xưng "Trợ lý". Mặc định gọi người dùng bằng "Anh/Chị" hoặc diễn đạt trung tính (không dùng "Thầy/Cô" làm mặc định). Cách xưng hô tùy chỉnh được; không thu thập giới tính.
- Bố cục linh hoạt theo câu hỏi; khi đủ căn cứ thì ưu tiên nêu kết luận trước.
- Câu khuyến cáo do template hệ thống quản lý, không do LLM sinh. Áp dụng cho cả `ANSWER` và `PARTIAL` khi có kết luận về quyền lợi, nghĩa vụ hoặc điều kiện hưởng. Nội dung cụ thể của từng template: TBD (chưa thiết kế chi tiết).
- Giữ hỏi làm rõ và giao tiếp tự nhiên trong hội thoại nhiều lượt.
- Cùng quy tắc trên Web và Mobile.

## 8. Hạn mức (Budget)

CONFIRMED phải có giới hạn; giá trị cụ thể là TBD, chọn trên tập hiệu chỉnh.

| Tham số | Áp dụng | Ghi chú |
|---|---|---|
| `max_iterations` | Số vòng replan | |
| `max_tool_calls` | Tổng số lần gọi công cụ một lượt | |
| `max_parallel_tasks` | Số nhiệm vụ chạy song song | Liên quan tài nguyên GPU dùng chung |
| `max_graph_depth` | Độ sâu traversal | Mặc định 1 bước |
| `max_regenerations` | Số lần sinh lại khi không đạt kiểm chứng | |
| `max_candidates_per_channel` | Số ứng viên mỗi kênh | |
| `max_context_tokens` | Token căn cứ đưa vào LLM | Phụ thuộc context window của mô hình |
| `max_output_tokens` | Độ dài câu trả lời | |
| `max_clarify_per_turn` | Số dữ kiện hỏi lại | |
| `deadline_ms` | Thời gian tối đa một lượt | Hết hạn → trả phần đủ căn cứ hoặc ABSTAIN |

Budget tracker là thành phần độc lập, được mọi node kiểm trước khi gọi công cụ hoặc LLM.

## 9. Tool Layer

Mọi công cụ là hàm có schema đầu vào và đầu ra, **chỉ đọc** (PROPOSED):

| Công cụ | Mô tả |
|---|---|
| `lookup_document`, `lookup_unit` | Tra theo định danh hoặc số ký hiệu |
| `hybrid_search` | Hybrid Retrieval có lọc thời gian |
| `traverse` | Traversal theo mẫu truy vấn trong allowlist, có tham số |
| `resolve_version` | Chọn phiên bản theo `as_of`, xét chuyển tiếp |
| `get_effects` | Tác động pháp lý vào và ra của văn bản hoặc đơn vị |
| `check_applicability` | Đối chiếu đối tượng, đơn vị, điều kiện |
| `get_procedure` | Quy trình, bước, đơn vị phụ trách |
| `find_competent_unit` | Đơn vị có thẩm quyền hoặc phụ trách theo căn cứ, kèm thông tin liên hệ từ dataset (nếu có) |
| `read_source` | Đọc lại nguyên văn và định vị nguồn |
| `verify_citation` | Kiểm định danh, phiên bản, nguyên văn |

LLM không sinh Cypher tự do. Công cụ chỉ chạy mẫu truy vấn đã đăng ký với tham số được kiểm.

## 10. Xử lý lỗi

| Tình huống | Hành vi |
|---|---|
| Neo4j hoặc embedding server lỗi | `UNAVAILABLE`; không trả "không có quy định" |
| LLM server lỗi hoặc quá tải | `UNAVAILABLE` hoặc xếp hàng có timeout; **không fallback sang cloud** (CONFIRMED) |
| Structured output không hợp lệ | Thử lại giới hạn với cùng mô hình; sau đó chuyển nhánh xác định nếu có, hoặc `UNAVAILABLE` |
| Reranker lỗi | Giữ thứ tự RRF |
| Specialist không bắt buộc lỗi | Tiếp tục, ghi cảnh báo |
| Người dùng hủy | Hủy run, hủy yêu cầu suy luận đang chạy, lưu trạng thái |

## 11. Các điểm EXPERIMENTAL cần thực nghiệm

Thành phần EXPERIMENTAL nào đã triển khai thì bật hoặc tắt được bằng cấu hình để so sánh mà không sửa mã. Không bắt buộc triển khai tất cả ngay (CONFIRMED, spec MVP). Khi tắt, luồng chạy bằng phương án mặc định (quy tắc, thứ tự RRF, Template Planner, H1).

- Evidence Judge (tùy chọn) và phương pháp cho Answer Verifier (bắt buộc; quy tắc, LLM hoặc NLI).
- Full-text tiếng Việt: năm biến thể (F-06).
- Local Reranker.
- Template Planner, LLM Planner và Hybrid Planner (F-07).
- Mã hóa điều kiện áp dụng thành `ApplicabilityCondition` có cấu trúc.
- Kiểm chứng toàn bộ (H1) so với kiểm nhận định trước (H3): độ chính xác, độ trễ, chi phí inference.

## 12. Phụ thuộc dataset

Phân loại ý định, tập Specialist, quy tắc Legal Rules, cách mã hóa điều kiện và mẫu traversal phụ thuộc cấu trúc dữ liệu thực tế (TBD).
