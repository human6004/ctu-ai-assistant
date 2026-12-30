# Kiến trúc phục vụ mô hình local

Trạng thái: **DRAFT** · Nhãn trạng thái theo [README](../README.md#quy-ước-trạng-thái-quyết-định).

> Chưa chốt mô hình cụ thể khi chưa phân tích hạ tầng (CONFIRMED). Tên mô hình trong tài liệu chỉ là **ứng viên để đánh giá**.

## 1. Hai chế độ mô hình

| Quy tắc | Trạng thái |
|---|---|
| Local model là chế độ chạy chính, gồm cả khi triển khai tại trường ([ADR-0001](adr/0001-hai-che-do-mo-hinh.md)) | CONFIRMED |
| API model (cloud) chỉ để test luồng trên bộ dữ liệu thử nghiệm riêng được phép gửi ra ngoài, kể cả ngữ cảnh và căn cứ truy xuất | CONFIRMED |
| Không tự động fallback sang cloud khi local lỗi | CONFIRMED |
| API nội bộ giữa các dịch vụ dùng bình thường | CONFIRMED |

Cơ chế (PROPOSED):

- Chế độ được chọn trong model assignment theo vai trò (`router`, `generator`, `embedding`…); cả hai chế độ đi qua cùng `ChatModelPort` và `EmbeddingPort`.
- Chỉ cấu hình thử nghiệm cô lập mới cho chọn API model. Khi thiếu bộ thử được phép gửi, dùng local hoặc adapter giả trong test. Không gắn bộ lọc quyền cloud vào retrieval.
- Kết quả mỗi lượt ghi lại provider và profile đã dùng.
- Khi triển khai tại trường: cấu hình chỉ chấp nhận endpoint nội bộ; container `api` và Builder không ra Internet (chặn egress).

## 2. Model Provider Abstraction

Mục tiêu: thay mô hình hoặc inference engine **không cần sửa** LangGraph, retrieval hay Builder (CONFIRMED yêu cầu, PROPOSED thiết kế).

```mermaid
flowchart LR
    subgraph CORE["Logic nghiệp vụ"]
        LG["LangGraph nodes"]
        RET["Retrieval"]
        BLD["Builder"]
    end
    subgraph PORTS["Ports"]
        CHAT["ChatModelPort<br/>generate, stream, structured"]
        EMBP["EmbeddingPort"]
        RRP["RerankerPort"]
    end
    REG["Model Registry<br/>(model profile + assignment)"]
    subgraph ADAPTERS["Adapters"]
        OAI["OpenAI-compatible adapter<br/>(vLLM, Ollama, llama.cpp server)"]
        TEI["Embedding/Rerank adapter"]
        DEV["API model adapter<br/>(chỉ test luồng)"]
    end
    LG --> CHAT
    RET --> EMBP
    RET --> RRP
    BLD --> EMBP
    CHAT --> REG
    EMBP --> REG
    RRP --> REG
    REG --> OAI
    REG --> TEI
    REG -.-> DEV
```

- **Model profile**: engine, endpoint nội bộ, model id, quantization, context window, khả năng (tool calling, JSON Schema output, streaming), tham số sinh mặc định.
- **Model assignment** theo vai trò: `router`, `planner`, `generator`, `judge`, `embedding`, `reranker`. Có thể dùng mô hình nhỏ cho router và mô hình lớn hơn cho generator.
- Kết quả mỗi lượt trả lời ghi lại profile đã dùng, phục vụ đánh giá và điều tra.
- Đổi model embedding kéo theo release đồ thị mới vì vector không tương thích (xem [KG_BUILDER.md](KG_BUILDER.md)).

Nhận định: vLLM, Ollama và llama.cpp server đều cung cấp API tương thích OpenAI Chat Completions, nên một adapter chung có thể phục vụ nhiều engine. Khác biệt về structured output và tool calling được khai báo trong model profile để node chọn cách gọi phù hợp.

## 3. So sánh inference engine

| Tiêu chí | Ollama | vLLM | llama.cpp server |
|---|---|---|---|
| Mục tiêu | Dễ cài, dễ dùng | Thông lượng cao, nhiều người dùng đồng thời | Gọn nhẹ, chạy CPU hoặc GPU, định dạng GGUF |
| API | Native và tương thích OpenAI ([docs](https://docs.ollama.com/api/openai-compatibility)) | Tương thích OpenAI ([docs](https://docs.vllm.ai/en/stable/serving/online_serving/openai_compatible_server/)) | Tương thích OpenAI |
| Structured output | Tham số `format` nhận JSON Schema ([docs](https://docs.ollama.com/capabilities/structured-outputs)) | JSON Schema, regex, grammar, choice ([docs](https://docs.vllm.ai/en/stable/features/structured_outputs/)) | Grammar (GBNF), JSON Schema |
| Tool calling | Có, phụ thuộc mô hình; có báo cáo xung đột khi dùng đồng thời `tools` và `response_format` trên bản tự host ([issue #13750](https://github.com/ollama/ollama/issues/13750)) | Có, cần bật parser phù hợp mô hình; hỗ trợ `tool_choice` auto, required, named ([docs](https://docs.vllm.ai/en/stable/features/tool_calling/)) | Có, phụ thuộc template |
| Đồng thời | Mặc định một yêu cầu song song mỗi mô hình (`OLLAMA_NUM_PARALLEL`), bộ nhớ tăng theo số song song × context | Continuous batching, PagedAttention | Có slot song song |
| Phần cứng | CPU, GPU NVIDIA/AMD, Apple | Chủ yếu GPU (NVIDIA tốt nhất) | Rộng nhất |
| Phù hợp | Phát triển, demo, máy cá nhân | Máy chủ GPU của trường, nhiều người dùng | Máy không có GPU mạnh, thử nghiệm quantization |

Đề xuất (PROPOSED):

- Giai đoạn luận văn (CONFIRMED 11/12/2026): **vLLM** trên Colab Pro ([DEPLOYMENT §1.1](DEPLOYMENT.md#11-giai-đoạn-luận-văn-confirmed-11122026)); Ollama là dự phòng nếu vLLM không chạy được trên GPU được cấp. Mô hình tải từ Hugging Face; cache trọng số trên Google Drive để giảm thời gian khởi động phiên.
- Điều kiện chọn mô hình từ Hugging Face: kiến trúc được vLLM hỗ trợ ([Supported models](https://docs.vllm.ai/en/latest/models/supported_models.html)); vừa VRAM (T4 16 GB không có bf16: dùng fp16 hoặc bản lượng tử AWQ/GPTQ); giấy phép cho phép, mô hình gated cần HF token; ưu tiên safetensors hoặc AWQ/GPTQ, GGUF dành cho Ollama. Mô hình cụ thể chọn theo §8.
- Production: vLLM nếu máy chủ có GPU NVIDIA phù hợp; nếu không, llama.cpp server. Quyết định cuối là TBD theo hạ tầng.
- Không phụ thuộc tính năng riêng của một engine trong logic nghiệp vụ.

## 4. Vai trò mô hình và yêu cầu năng lực

| Vai trò | Yêu cầu chính | Ghi chú |
|---|---|---|
| Router, trích slot | Structured output ổn định, độ trễ thấp | Có thể dùng mô hình nhỏ |
| Planner | Structured output (DAG), hiểu tiếng Việt | Có thể dùng chung với generator |
| Generator | Tiếng Việt hành chính và pháp lý tốt, bám căn cứ, context window đủ cho căn cứ | Mô hình lớn nhất trong ngân sách phần cứng |
| Judge: Evidence Judge (EXPERIMENTAL) và Answer Verifier (bắt buộc, F-05) | Phân loại hỗ trợ/không hỗ trợ theo rubric | Mặc định dùng chung Local LLM với generator, prompt riêng; không bắt buộc tải thêm mô hình. Mô hình riêng chỉ cân nhắc nếu thực nghiệm cho thấy thiên lệch tự đánh giá đáng kể |
| Embedding | Truy xuất tiếng Việt, độ dài đầu vào đủ cho một điều khoản | Xem §5 |
| Reranker (EXPERIMENTAL) | Cross-encoder tiếng Việt | Xem §5 |

Họ mô hình open-weight cần đưa vào đánh giá (ứng viên, chưa chọn): các họ có hỗ trợ tiếng Việt và tool calling như Qwen, Gemma, Llama, gpt-oss, cùng các bản tinh chỉnh tiếng Việt. Dự án tham khảo đã có lượt benchmark với một mô hình Qwen cỡ nhỏ chạy local, cho thấy hướng này khả thi về mặt vận hành; chất lượng trên văn bản CTU vẫn phải đo lại.

## 5. Embedding và reranker

| Ứng viên | Loại | Thông tin từ model card hoặc benchmark công khai | Ghi chú |
|---|---|---|---|
| `BAAI/bge-m3` | Embedding đa ngôn ngữ | Baseline đa ngôn ngữ, 1024 chiều | Dùng làm mốc so sánh |
| `AITeamVN/Vietnamese_Embedding` | Embedding tiếng Việt, tinh chỉnh từ BGE-M3 | 1024 chiều, độ dài tối đa 2048 token, Apache 2.0; tự báo cáo vượt BGE-M3 trên Zalo Legal 2021 ([model card](https://huggingface.co/AITeamVN/Vietnamese_Embedding)) | Số liệu tự báo cáo |
| `Qwen/Qwen3-Embedding-0.6B`, `-4B` | Embedding đa ngôn ngữ | Trong một benchmark cộng đồng trên VN-MTEB (24 tác vụ retrieval), bản 4B đứng đầu, bản 0.6B xếp trên `bge-m3` một chút; trên Zalo Legal Text Retrieval bản 4B đạt NDCG@10 ≈ 0,80, bản 0.6B ≈ 0,74 ([VN-MTEB benchmark](https://dangvansam.github.io/vietnamese-embedding-benchmark/)) | Benchmark nội bộ của tác giả, không phải kết quả MTEB chính thức; bản 4B tốn tài nguyên hơn |
| Các mô hình khác trong cùng benchmark | Embedding | `Snowflake/snowflake-arctic-embed-l-v2.0`, `GreenNode/GreenNode-Embedding-Large-VN-*`, `google/embeddinggemma-300m` | Có thể đưa vào vòng lọc |
| `BAAI/bge-reranker-v2-m3` | Reranker | Ứng viên đa ngôn ngữ ([model card](https://huggingface.co/BAAI/bge-reranker-v2-m3)) | EXPERIMENTAL |
| `Qwen/Qwen3-Reranker-0.6B`, `-4B` | Reranker | Xếp trên `bge-reranker-v2-m3` ở 3 tác vụ reranking của VN-MTEB trong benchmark nêu trên; cần phục vụ qua vLLM với cấu hình riêng | EXPERIMENTAL |
| `AITeamVN/Vietnamese_Reranker` | Reranker tiếng Việt | Xếp thấp nhất trong 6 reranker của benchmark nêu trên, dù các tác vụ đó không thuộc lĩnh vực pháp lý | EXPERIMENTAL |

Nhận định:

- Các kết quả công khai mâu thuẫn nhau: model card của `AITeamVN/Vietnamese_Embedding` báo cáo vượt `bge-m3` trên Zalo Legal, còn benchmark cộng đồng trên VN-MTEB xếp nó dưới `bge-m3`. Hai nguồn đo trên tập và cách chạy khác nhau, nên không thể chọn mô hình chỉ dựa vào số liệu công khai.
- Zalo Legal là văn bản quy phạm pháp luật quốc gia. Văn bản nội bộ CTU có văn phong hành chính và thuật ngữ riêng, nên phải đo lại trên dữ liệu CTU trước khi chọn (xem [EVALUATION.md](EVALUATION.md)).

Phục vụ embedding và reranker (CONFIRMED 11/12/2026): **một container embedding chạy CPU trên laptop** (ứng viên Hugging Face Text Embeddings Inference hoặc Infinity), tiến trình API và Builder dùng chung. Không phụ thuộc Colab, nên tìm kiếm ngữ nghĩa vẫn chạy khi test bằng API model. Mô hình cỡ `bge-m3` chạy được trên CPU; nếu mô hình thắng khi đánh giá quá nặng cho CPU (ví dụ `Qwen3-Embedding-4B`), phải xem lại quyết định này.

## 6. Các yếu tố kỹ thuật cần nghiên cứu

| Yếu tố | Vấn đề | Trạng thái |
|---|---|---|
| Quantization | 4-bit hoặc 8-bit giảm bộ nhớ nhưng có thể giảm chất lượng tiếng Việt và độ ổn định structured output | EXPERIMENTAL, đo trên tập đánh giá |
| Context window | Căn cứ pháp lý dài; context dài tăng bộ nhớ KV cache theo số yêu cầu đồng thời | TBD theo mô hình |
| Structured output | Cần cho router, planner, claims; dùng constrained decoding của engine và luôn validate bằng Pydantic | PROPOSED |
| Tool calling | Không bắt buộc dùng tool calling gốc của mô hình: LangGraph có thể chọn công cụ bằng structured output hoặc bằng quy tắc | PROPOSED |
| Thinking/reasoning mode | Một số mô hình có chế độ suy luận dài; tăng độ trễ; không hiển thị nội dung suy luận cho người dùng | EXPERIMENTAL |
| Phần cứng | Luận văn: Colab Pro (T4 16 GB, L4 24 GB hoặc A100 40 GB, không đảm bảo loại); mô hình phải chạy được trên mức thấp nhất được chọn. Production: TBD | CONFIRMED (luận văn) |
| Warm-up, keep-alive | Tránh tải lại mô hình khi có yêu cầu đầu tiên | PROPOSED |

## 7. KAG, RAG, fine-tuning và LoRA

| Cách tiếp cận | Ý nghĩa | Vai trò trong dự án |
|---|---|---|
| RAG | Truy xuất đoạn văn bản liên quan rồi đưa vào ngữ cảnh mô hình ([Lewis et al., 2020](https://arxiv.org/abs/2005.11401)) | Baseline so sánh |
| KAG | Tri thức được biểu diễn theo schema, liên kết với nguyên văn, kết hợp truy vấn có cấu trúc, tìm kiếm ngữ nghĩa và suy luận logic trước khi sinh ([Liang et al., 2024](https://arxiv.org/abs/2409.13731)) | Nền tảng tri thức của hệ thống |
| Agentic Knowledge Graph | Agent điều phối truy xuất, suy luận, kiểm chứng trên đồ thị tri thức, có vòng lặp và hỏi làm rõ | Hướng tiếp cận chính (CONFIRMED) |
| Fine-tuning toàn phần | Cập nhật toàn bộ trọng số mô hình | Không dùng để nạp tri thức pháp luật |
| LoRA / QLoRA | Tinh chỉnh tham số hiệu quả bằng ma trận hạng thấp ([Hu et al., 2021](https://arxiv.org/abs/2106.09685)) | Có thể cân nhắc cho hành vi (định dạng, phân loại ý định), không cho tri thức — EXPERIMENTAL, ngoài phạm vi chính |

Lý do không fine-tune bằng toàn bộ văn bản (PROPOSED): văn bản thay đổi theo thời gian và mô hình không biết phiên bản nào có hiệu lực; tri thức trong trọng số không trích dẫn được nguồn; mỗi lần cập nhật văn bản lại phải huấn luyện lại; chi phí GPU lớn. Tri thức pháp lý vì vậy nằm trong Knowledge Graph, mô hình chỉ cần năng lực hiểu và diễn đạt.

## 8. Quy trình chọn mô hình (PROPOSED)

1. Thu thập thông tin phần cứng của trường (TBD).
2. Lập danh sách ứng viên vừa phần cứng (kể cả bản quantized).
3. Lọc nhanh bằng kiểm tra năng lực: structured output hợp lệ, tiếng Việt, theo căn cứ.
4. Đánh giá trên tập hiệu chỉnh theo [EVALUATION.md](EVALUATION.md): chất lượng, độ trễ (TTFT, tokens/s), bộ nhớ.
5. Chọn model profile cho từng vai trò; ghi ADR.
